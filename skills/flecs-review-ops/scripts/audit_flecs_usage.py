#!/usr/bin/env python3
"""Static auditor for Flecs v4.2.0 pitfalls in C/C++ and .flecs codebases."""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

EXTENSIONS = {".h", ".hpp", ".inl", ".c", ".cc", ".cpp", ".cxx", ".flecs"}
SKIP_DIRS = {"build", ".git", "_deps", "out", "CMakeFiles", "node_modules", "__pycache__"}
SEVERITY_RANK = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}

NON_STORED_RECEIVERS = {"e", "it", "world", "w", "ecs", "stage", "builder"}


@dataclass
class Finding:
    severity: str
    rule: str
    file: str
    line: int
    message: str


def strip_comments_preserve_lines(text: str) -> str:
    """Replace // and /* */ comment contents with spaces while keeping newlines."""
    out: list[str] = []
    i = 0
    n = len(text)
    in_str = False
    str_ch = ""
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == str_ch:
                in_str = False
            i += 1
            continue
        if ch in ('"', "'"):
            in_str = True
            str_ch = ch
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "/":
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            out.append("  ")
            i += 2
            while i < n and not (text[i] == "*" and i + 1 < n and text[i + 1] == "/"):
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            if i + 1 < n:
                out.append("  ")
                i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def extract_angle_block(text: str, lt_idx: int) -> tuple[str, int]:
    """Extract balanced <...> template argument list starting at lt_idx."""
    if lt_idx >= len(text) or text[lt_idx] != "<":
        return "", lt_idx
    depth = 0
    i = lt_idx
    n = len(text)
    while i < n:
        if text[i : i + 2] == "->":
            i += 2
            continue
        c = text[i]
        if c == "<":
            depth += 1
        elif c == ">":
            depth -= 1
            if depth == 0:
                return text[lt_idx + 1 : i], i + 1
        i += 1
    return text[lt_idx + 1 :], n


def extract_paren_block(text: str, lp_idx: int) -> tuple[str, int]:
    """Extract balanced (...) argument list starting at lp_idx."""
    if lp_idx >= len(text) or text[lp_idx] != "(":
        return "", lp_idx
    depth = 0
    i = lp_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == "(":
            depth += 1
        elif c == ")":
            depth -= 1
            if depth == 0:
                return text[lp_idx + 1 : i], i + 1
        i += 1
    return text[lp_idx + 1 :], n


def extract_balanced_statement(text: str, start_idx: int) -> tuple[str, int]:
    """Extract from start_idx up to the terminating ';' at brace/paren depth 0."""
    p_depth = 0
    b_depth = 0
    i = start_idx
    n = len(text)
    while i < n:
        c = text[i]
        if c == "(":
            p_depth += 1
        elif c == ")":
            p_depth = max(0, p_depth - 1)
        elif c == "{":
            b_depth += 1
        elif c == "}":
            b_depth = max(0, b_depth - 1)
        elif c == ";" and p_depth == 0 and b_depth == 0:
            return text[start_idx : i + 1], i + 1
        i += 1
    return text[start_idx:], n


def line_of(text: str, idx: int) -> int:
    return text.count("\n", 0, idx) + 1


def split_top_level_types(tmpl_inner: str) -> list[str]:
    """Split template arguments at top-level commas, stripping const/&/* qualifiers."""
    parts: list[str] = []
    depth = 0
    start = 0
    for i, c in enumerate(tmpl_inner):
        if c == "<":
            depth += 1
        elif c == ">":
            depth = max(0, depth - 1)
        elif c == "," and depth == 0:
            parts.append(tmpl_inner[start:i].strip())
            start = i + 1
    tail = tmpl_inner[start:].strip()
    if tail:
        parts.append(tail)
    cleaned: list[str] = []
    for p in parts:
        p = re.sub(r"^(?:const|volatile)\s+", "", p).rstrip("&* ").strip()
        if p:
            cleaned.append(p)
    return cleaned


def find_callback_start(stmt: str) -> int:
    """Return index of .each( or .run( on the system builder, or len(stmt)."""
    positions = [m.start() for m in re.finditer(r"\.(?:each|run)\s*\(", stmt)]
    return min(positions) if positions else len(stmt)


def audit_cpp_file(path: Path, raw_text: str) -> list[Finding]:
    findings: list[Finding] = []
    text = strip_comments_preserve_lines(raw_text)
    path_str = str(path)

    # 1. System rules: MT writes, stored-handle-without-stage, cached query in callback
    for m in re.finditer(r"\.system\s*(?=<|\()", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        ln = line_of(text, m.start())
        cb_pos = find_callback_start(stmt)
        builder = stmt[:cb_pos]
        body = stmt[cb_pos:]

        # Parse .system<...>(...) template args cleanly
        tmpl_types: set[str] = set()
        after_sys = stmt[len(".system") :].lstrip()
        if after_sys.startswith("<"):
            inner, _ = extract_angle_block(after_sys, 0)
            tmpl_types.update(split_top_level_types(inner))

        # 1a. Multi-threaded systems missing .write<T>() / .write(Wildcard) / .write<Enum>()
        if ".multi_threaded(" in builder:
            has_wildcard_write = bool(re.search(r"\.write\s*\(\s*flecs::Wildcard\s*\)", builder))
            declared_writes: set[str] = set()
            for wm in re.finditer(r"\.write\s*<", builder):
                w_inner, _ = extract_angle_block(builder, wm.end() - 1)
                declared_writes.add(w_inner.strip())
            declared_writes.update(re.findall(r"\.write\s*\(\s*([A-Za-z0-9_:]+)\s*\)", builder))

            if (".destruct(" in body or "ecs_delete(" in body) and not has_wildcard_write:
                findings.append(
                    Finding(
                        "HIGH",
                        "mt-missing-write-wildcard",
                        path_str,
                        ln,
                        ".multi_threaded() system calls destruct()/ecs_delete() without .write(flecs::Wildcard).",
                    )
                )

            for mut in re.finditer(r"\.(?:add|remove|set|emplace)\s*<", body):
                comp_raw, _ = extract_angle_block(body, mut.end() - 1)
                comp = comp_raw.strip()
                if not comp or has_wildcard_write:
                    continue
                if comp not in declared_writes and comp not in tmpl_types:
                    findings.append(
                        Finding(
                            "HIGH",
                            "mt-missing-write",
                            path_str,
                            line_of(text, m.start() + cb_pos + mut.start()),
                            f".multi_threaded() system mutates <{comp}> without .write<{comp}>() on builder.",
                        )
                    )

            # Non-template enum/tag writes: e.add(EnumType::Val) / e.set(EnumType::Val) / e.remove(EnumType::Val)
            enum_pat = re.compile(
                r"\b([A-Za-z_]\w*)\s*\.(?:add|remove|set)\s*\(\s*([A-Za-z_]\w*(?:::[A-Za-z_]\w*)*)::[A-Za-z_]\w*\s*\)"
            )
            for em in enum_pat.finditer(body):
                recv, enum_type = em.group(1), em.group(2)
                if recv in {"world", "w", "ecs", "stage"} or enum_type == "flecs":
                    continue
                if has_wildcard_write or enum_type in declared_writes or enum_type in tmpl_types:
                    continue
                findings.append(
                    Finding(
                        "HIGH",
                        "mt-missing-write-enum",
                        path_str,
                        line_of(text, m.start() + cb_pos + em.start()),
                        f".multi_threaded() system mutates enum/scoped ID {enum_type}::* without .write<{enum_type}>().",
                    )
                )

        # 1b. Stored entity handle mutated inside system callback without .stage(...)
        # e.g. h.target.destruct(), h->target.add<T>(), h.target.set(...), h.target.remove<T>()
        if body:
            stored_pat = re.compile(
                r"\b([A-Za-z_]\w*(?:(?:\.|->)[A-Za-z_]\w+)+)\s*\.(destruct|add|remove|set|emplace)\s*(?:<|\()"
            )
            for sm in stored_pat.finditer(body):
                chain = sm.group(1)
                root = re.split(r"\.|->", chain)[0]
                if root in NON_STORED_RECEIVERS or ".stage(" in chain or ".world(" in chain or "->world(" in chain:
                    continue
                findings.append(
                    Finding(
                        "HIGH",
                        "stored-handle-without-stage",
                        path_str,
                        line_of(text, m.start() + cb_pos + sm.start()),
                        f"Stored entity handle '{chain}' mutated inside system without .stage(it) (risks READONLY error).",
                    )
                )

    # 2. Cached query created inside .each( / .run( callback (allow uncached ecs_query!)
    for m in re.finditer(r"\.(?:each|run)\s*\(\s*\[[^\]]*\]\s*\(", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        flagged = False
        if re.search(r"query_builder[^;]*\.cached\s*\(", stmt):
            flagged = True
        else:
            for qm in re.finditer(r"\becs_query\s*\(", stmt):
                qargs, _ = extract_paren_block(stmt, qm.end() - 1)
                if any(
                    tok in qargs
                    for tok in (
                        "EcsQueryCacheAuto",
                        "EcsQueryCacheAll",
                        ".entity",
                        ".group_by",
                        ".order_by",
                        "EcsCascade",
                        "EcsQueryDetectChanges",
                    )
                ):
                    flagged = True
                    break
        if flagged:
            findings.append(
                Finding(
                    "HIGH",
                    "cached-query-in-callback",
                    path_str,
                    line_of(text, m.start()),
                    "Cached query appears to be created inside an each/run callback; pre-build and reuse instead.",
                )
            )

    # 3. Monitor combined with DontFragment or mixed events
    for m in re.finditer(r"\.observer\s*(?=<|\()", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        builder = stmt[: find_callback_start(stmt)]
        if "flecs::Monitor" in builder or "EcsMonitor" in builder:
            ev_count = len(re.findall(r"\.event\s*\(", builder))
            if ev_count > 1:
                findings.append(
                    Finding(
                        "HIGH",
                        "monitor-mixed-events",
                        path_str,
                        line_of(text, m.start()),
                        "flecs::Monitor cannot be combined with other .event() calls on the same observer.",
                    )
                )

    if ("flecs::Monitor" in text or "EcsMonitor" in text) and (
        "flecs::DontFragment" in text or "dont_fragment" in text
    ):
        findings.append(
            Finding(
                "MEDIUM",
                "monitor-with-dont-fragment-check",
                path_str,
                1,
                "File references both Monitor and DontFragment; verify Monitor does not observe a DontFragment component.",
            )
        )

    # 4. detect_changes without const / .in() (handles nested templates)
    for m in re.finditer(r"query_builder\s*<", text):
        tmpl, end_ang = extract_angle_block(text, m.end() - 1)
        stmt, _ = extract_balanced_statement(text, m.start())
        if ".detect_changes(" in stmt or "EcsQueryDetectChanges" in stmt:
            if "const " not in tmpl and ".in(" not in stmt:
                findings.append(
                    Finding(
                        "MEDIUM",
                        "detect-changes-non-const",
                        path_str,
                        line_of(text, m.start()),
                        f"detect_changes() query <{tmpl}> lacks const / .in(), which can self-dirty on iteration.",
                    )
                )

    # 5. run_pipeline() without frame_begin() in same file
    rp = re.search(r"(?:\.|->)run_pipeline\s*\(|\becs_run_pipeline\s*\(", text)
    if rp and not re.search(r"\bframe_begin\s*\(|\becs_frame_begin\s*\(", text):
        findings.append(
            Finding(
                "MEDIUM",
                "run-pipeline-without-frame-begin",
                path_str,
                line_of(text, rp.start()),
                "run_pipeline() called without frame_begin()/ecs_frame_begin() in file; worker threads in multi_threaded() systems will see delta_time() == 0.",
            )
        )

    # 6. Legacy v3 API idioms
    v3_patterns = [
        (r"\bfilter_builder\b|\becs_filter\s*\(", "v3-filter-api", "v3 filter API removed in v4; use query_builder / ecs_query."),
        (r"\bEcsUnSet\b", "v3-unset-event", "EcsUnSet removed in v4; use EcsOnRemove / flecs::OnRemove."),
        (r"\bflecs::Union\b|\bEcsUnion\b", "v3-union-trait", "flecs::Union replaced by DontFragment + Exclusive in v4."),
        (r"\bno_readonly\s*\(", "v3-no-readonly", "no_readonly() renamed to immediate() in v4."),
        (r"\.iter\s*\(\s*\[[^\]]*\]\s*\([^)]*,", "v3-iter-callback", "v3 query/system .iter(callback) replaced by .run([](flecs::iter& it){...}) in v4."),
        (r"\.set_override\s*(?:<|\()|\becs_override\s*\(", "v3-set-override", "v3 set_override/ecs_override renamed to set_auto_override/auto_override in v4."),
        (r"\becs_get_fullpath\b|\becs_new_entity\b", "v3-renamed-c-api", "v3 C function removed/renamed in v4 (see c-api-cheatsheet)."),
    ]
    for pat, rule, msg in v3_patterns:
        for m in re.finditer(pat, text):
            findings.append(Finding("MEDIUM", rule, path_str, line_of(text, m.start()), msg))

    return findings


def audit_flecs_script(path: Path, raw_text: str) -> list[Finding]:
    """Audit .flecs scripts for v4.2.0 header order, include paths, @tree placement, and master-only syntax."""
    findings: list[Finding] = []
    text = strip_comments_preserve_lines(raw_text)
    path_str = str(path)
    lines = text.splitlines()

    brace_depth = 0
    seen_body = False
    header_stage = 0  # 1=module, 2=include, 3=using
    seen_module = False

    for idx, raw_line in enumerate(lines):
        lineno = idx + 1
        s = raw_line.strip()
        if not s:
            continue

        # Check master-only syntax anywhere
        if re.search(r"\bprop\s+\w+\s*:\s*value\s*\(", s):
            findings.append(
                Finding(
                    "HIGH",
                    "script-master-only-syntax",
                    path_str,
                    lineno,
                    "Master-only 'prop x: value(T)' syntax is invalid in Flecs v4.2.0; use 'prop x: template T'.",
                )
            )
        if re.search(r"\bawait\s+(?:next_frame|delay)\s*\(", s):
            findings.append(
                Finding(
                    "HIGH",
                    "script-master-only-syntax",
                    path_str,
                    lineno,
                    "Builtin 'next_frame()'/'delay()' are master-only and not present in Flecs v4.2.0.",
                )
            )

        # Header order checks at root scope
        if brace_depth == 0:
            hm = re.match(r"^(module|include|using)\s+(.+)$", s)
            if hm:
                kw, arg = hm.group(1), hm.group(2).strip().rstrip(";")
                stage = {"module": 1, "include": 2, "using": 3}[kw]
                if seen_body or stage < header_stage or (kw == "module" and seen_module):
                    findings.append(
                        Finding(
                            "HIGH",
                            "script-header-order",
                            path_str,
                            lineno,
                            f"Header statement '{kw}' must appear at root before body in 'module -> include -> using' order.",
                        )
                    )
                header_stage = max(header_stage, stage)
                if kw == "module":
                    seen_module = True
                if kw == "include":
                    inc_target = arg.strip("\"'")
                    if ".." in inc_target or inc_target.startswith(("/", "\\")) or re.match(r"^[A-Za-z]:", inc_target):
                        findings.append(
                            Finding(
                                "HIGH",
                                "script-include-path",
                                path_str,
                                lineno,
                                f"Invalid include path '{inc_target}': '..' and absolute paths are forbidden in Flecs Script.",
                            )
                        )
            else:
                seen_body = True
        else:
            hm_nested = re.match(r"^(module|include|using)\s+", s)
            if hm_nested:
                findings.append(
                    Finding(
                        "HIGH",
                        "script-header-order",
                        path_str,
                        lineno,
                        f"Header statement '{hm_nested.group(1)}' is only allowed in root scope.",
                    )
                )

        # @tree Parent / @tree ChildOf must precede an entity/prefab/template declaration, not component assignments or '}'
        if re.match(r"^@tree\s+(?:Parent|ChildOf)\b", s):
            nxt = ""
            for j in range(idx + 1, len(lines)):
                cand = lines[j].strip()
                if cand:
                    nxt = cand
                    break
            valid_target = bool(
                re.match(r"^(?:prefab|template)\b", nxt)
                or (
                    nxt
                    and not nxt.startswith(("}", "@"))
                    and not re.match(r"^[A-Za-z_]\w*\s*[:=]", nxt)
                    and not re.match(r"^\(", nxt)
                )
            )
            if not valid_target:
                findings.append(
                    Finding(
                        "HIGH",
                        "script-tree-inside-block",
                        path_str,
                        lineno,
                        "@tree annotation must immediately precede an entity, prefab, or template declaration (not component assignments or '}').",
                    )
                )

        brace_depth += s.count("{") - s.count("}")
        brace_depth = max(0, brace_depth)

    return findings


def scan_paths(target: Path) -> tuple[int, list[Finding]]:
    files: list[Path] = []
    if target.is_file():
        files = [target]
    else:
        for p in target.rglob("*"):
            if p.is_file() and p.suffix.lower() in EXTENSIONS:
                if not any(part in SKIP_DIRS for part in p.parts):
                    files.append(p)

    all_findings: list[Finding] = []
    scanned = 0
    for f in sorted(files):
        txt = f.read_text(encoding="utf-8", errors="ignore")
        if f.suffix.lower() == ".flecs":
            scanned += 1
            all_findings.extend(audit_flecs_script(f, txt))
        elif "flecs" in txt or "ecs_" in txt or "ECS_" in txt:
            scanned += 1
            all_findings.extend(audit_cpp_file(f, txt))
    return scanned, all_findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit C/C++ and .flecs files for Flecs v4.2.0 pitfalls.")
    parser.add_argument("target", nargs="?", default=".", help="Directory or file to scan")
    parser.add_argument("--json", action="store_true", help="Emit findings as JSON")
    parser.add_argument(
        "--fail-on",
        choices=["HIGH", "MEDIUM", "LOW", "NONE"],
        default="NONE",
        help="Exit with code 1 if any finding meets or exceeds this severity",
    )
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        print(f"Target not found: {target}", file=sys.stderr)
        return 2

    scanned, findings = scan_paths(target)

    if args.json:
        payload = {"files_scanned": scanned, "findings": [asdict(f) for f in findings]}
        print(json.dumps(payload, indent=2, ensure_ascii=False))
    else:
        print(f"Scanned {scanned} Flecs source files; found {len(findings)} potential findings.")
        for item in findings:
            print(f"[{item.severity}] {item.rule} | {item.file}:{item.line} -> {item.message}")

    if args.fail_on != "NONE":
        threshold = SEVERITY_RANK[args.fail_on]
        if any(SEVERITY_RANK[f.severity] >= threshold for f in findings):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
