#!/usr/bin/env python3
"""Static auditor for common Flecs v4.x pitfalls in C/C++/.flecs codebases."""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path

EXTENSIONS = {".h", ".hpp", ".inl", ".c", ".cc", ".cpp", ".cxx", ".flecs"}
SKIP_DIRS = {"build", ".git", "_deps", "out", "CMakeFiles", "node_modules"}


@dataclass
class Finding:
    severity: str
    rule: str
    file: Path
    line: int
    message: str


def strip_comments_preserve_lines(text: str) -> str:
    """Replace // and /* */ comment contents with spaces while keeping newlines."""
    out = []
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


def audit_cpp_file(path: Path, raw_text: str) -> list[Finding]:
    findings: list[Finding] = []
    text = strip_comments_preserve_lines(raw_text)

    # 1. Multithreaded systems doing undeclared structural mutations
    for m in re.finditer(r"\.system\s*(?:<[^>]*>)?\s*\(", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        if ".multi_threaded(" not in stmt:
            continue
        ln = line_of(text, m.start())
        # Check header builder before .each( / .run(
        cb_pos = min(
            [p for p in (stmt.find(".each("), stmt.find(".run(")) if p != -1],
            default=len(stmt),
        )
        builder = stmt[:cb_pos]
        body = stmt[cb_pos:]

        has_wildcard_write = bool(re.search(r"\.write\s*\(\s*flecs::Wildcard\s*\)", builder))
        declared_writes = set(re.findall(r"\.write\s*<\s*([^>\s]+)\s*>", builder))
        declared_writes.update(re.findall(r"\.write\s*\(\s*([A-Za-z0-9_:]+)\s*\)", builder))

        if (".destruct(" in body or "ecs_delete(" in body) and not has_wildcard_write:
            findings.append(
                Finding(
                    "HIGH",
                    "mt-missing-write-wildcard",
                    path,
                    ln,
                    ".multi_threaded() system calls destruct()/ecs_delete() without .write(flecs::Wildcard).",
                )
            )

        for mut in re.finditer(r"\.(?:add|remove|set|emplace)\s*<\s*([A-Za-z0-9_:]+)\s*>", body):
            comp = mut.group(1)
            # Skip if component is directly in .system<...>(...) or already declared in .write<comp>()
            if comp not in declared_writes and not has_wildcard_write:
                # Avoid noisy match if comp is in template args of .system<...>()
                sys_tmpl = re.search(r"^\.system\s*<([^>]*)>", builder)
                tmpl_txt = sys_tmpl.group(1) if sys_tmpl else ""
                if comp not in tmpl_txt:
                    findings.append(
                        Finding(
                            "HIGH",
                            "mt-missing-write",
                            path,
                            line_of(text, m.start() + cb_pos + mut.start()),
                            f".multi_threaded() system mutates <{comp}> without .write<{comp}>() on builder.",
                        )
                    )

    # 2. Cached query created inside .each( / .run( / loops
    for m in re.finditer(r"\.(?:each|run)\s*\(\s*\[[^\]]*\]\s*\(", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        if re.search(r"query_builder[^;]*\.cached\s*\(", stmt) or "ecs_query(" in stmt:
            findings.append(
                Finding(
                    "HIGH",
                    "cached-query-in-callback",
                    path,
                    line_of(text, m.start()),
                    "Cached query appears to be created inside an each/run callback; pre-build and reuse instead.",
                )
            )

    # 3. Monitor combined with DontFragment or mixed events
    for m in re.finditer(r"\.observer\s*(?:<[^>]*>)?\s*\(", text):
        stmt, _ = extract_balanced_statement(text, m.start())
        if "flecs::Monitor" in stmt or "EcsMonitor" in stmt:
            ev_count = len(re.findall(r"\.event\s*\(", stmt))
            if ev_count > 1:
                findings.append(
                    Finding(
                        "HIGH",
                        "monitor-mixed-events",
                        path,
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
                path,
                1,
                "File references both Monitor and DontFragment; verify Monitor does not observe a DontFragment component.",
            )
        )

    # 4. detect_changes without .skip() or non-const query
    if "detect_changes" in text or "EcsQueryDetectChanges" in text:
        for m in re.finditer(r"query_builder\s*<([^>]+)>[^;]*\.detect_changes\s*\(", text):
            tmpl = m.group(1)
            if "const " not in tmpl and ".in()" not in extract_balanced_statement(text, m.start())[0]:
                findings.append(
                    Finding(
                        "MEDIUM",
                        "detect-changes-non-const",
                        path,
                        line_of(text, m.start()),
                        f"detect_changes() query <{tmpl}> lacks const / .in(), which can self-dirty on iteration.",
                    )
                )

    # 5. Legacy v3 API idioms
    v3_patterns = [
        (r"\bfilter_builder\b|\becs_filter\s*\(", "v3-filter-api", "v3 filter API removed in v4; use query_builder / ecs_query."),
        (r"\bEcsUnSet\b", "v3-unset-event", "EcsUnSet removed in v4; use EcsOnRemove / flecs::OnRemove."),
        (r"\bflecs::Union\b|\bEcsUnion\b", "v3-union-trait", "flecs::Union replaced by DontFragment + Exclusive in v4."),
        (r"\bno_readonly\s*\(", "v3-no-readonly", "no_readonly() renamed to immediate() in v4."),
        (r"\becs_get_fullpath\b|\becs_new_entity\b", "v3-renamed-c-api", "v3 C function removed/renamed in v4 (see MigrationGuide)."),
    ]
    for pat, rule, msg in v3_patterns:
        for m in re.finditer(pat, text):
            findings.append(Finding("MEDIUM", rule, path, line_of(text, m.start()), msg))

    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit C/C++/.flecs files for Flecs v4.x pitfalls.")
    parser.add_argument("target", nargs="?", default=".", help="Directory or file to scan")
    args = parser.parse_args()

    target = Path(args.target)
    if not target.exists():
        print(f"Target not found: {target}", file=sys.stderr)
        return 2

    files: list[Path] = []
    if target.is_file():
        files = [target]
    else:
        for p in target.rglob("*"):
            if p.is_file() and p.suffix.lower() in EXTENSIONS:
                if not any(part in SKIP_DIRS for part in p.parts):
                    files.append(p)

    all_findings: list[Finding] = []
    for f in sorted(files):
        txt = f.read_text(encoding="utf-8", errors="ignore")
        if "flecs" not in txt and "ecs_" not in txt and "ECS_" not in txt and f.suffix.lower() != ".flecs":
            continue
        if f.suffix.lower() != ".flecs":
            all_findings.extend(audit_cpp_file(f, txt))

    print(f"Scanned {len(files)} source files; found {len(all_findings)} potential findings.")
    for item in all_findings:
        print(f"[{item.severity}] {item.rule} | {item.file}:{item.line} -> {item.message}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
