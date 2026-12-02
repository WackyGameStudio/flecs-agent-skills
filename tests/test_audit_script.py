#!/usr/bin/env python3
"""Unit and repository-integrity tests for flecs-agent-skills v0.2.0."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "skills" / "flecs-review-ops" / "scripts" / "audit_flecs_usage.py"
sys.path.insert(0, str(SCRIPT_PATH.parent))

import audit_flecs_usage as audit  # noqa: E402


class TestAuditCppRules(unittest.TestCase):
    def _audit_cpp(self, code: str) -> list[audit.Finding]:
        return audit.audit_cpp_file(Path("sample.cpp"), code)

    def _rules(self, code: str) -> list[str]:
        return [f.rule for f in self._audit_cpp(code)]

    def test_mt_missing_write_and_fixed(self) -> None:
        bad = """
        world.system<Position, const Velocity>("Move")
            .multi_threaded()
            .each([](flecs::iter& it, size_t i, Position& p, const Velocity& v) {
                it.entity(i).add<NetDirty>();
            });
        """
        self.assertIn("mt-missing-write", self._rules(bad))

        good = """
        world.system<Position, const Velocity>("Move")
            .multi_threaded()
            .write<NetDirty>()
            .each([](flecs::iter& it, size_t i, Position& p, const Velocity& v) {
                it.entity(i).add<NetDirty>();
            });
        """
        self.assertEqual(self._rules(good), [])

    def test_mt_missing_write_enum_and_wildcard(self) -> None:
        bad_enum = """
        world.system<Position>("StateSys")
            .multi_threaded()
            .each([](flecs::entity e, Position&) {
                e.add(ActorState::Moving);
            });
        """
        self.assertIn("mt-missing-write-enum", self._rules(bad_enum))

        good_enum = """
        world.system<Position>("StateSys")
            .multi_threaded()
            .write<ActorState>()
            .each([](flecs::entity e, Position&) {
                e.add(ActorState::Moving);
            });
        """
        self.assertEqual(self._rules(good_enum), [])

        bad_del = """
        world.system<Lifetime>("Cleanup")
            .multi_threaded()
            .each([](flecs::entity e, Lifetime& l) {
                e.destruct();
            });
        """
        self.assertIn("mt-missing-write-wildcard", self._rules(bad_del))

        good_del = """
        world.system<Lifetime>("Cleanup")
            .multi_threaded()
            .write(flecs::Wildcard)
            .each([](flecs::entity e, Lifetime& l) {
                e.destruct();
            });
        """
        self.assertEqual(self._rules(good_del), [])

    def test_stored_handle_without_stage(self) -> None:
        bad = """
        world.system<TargetHolder>("Despawn")
            .each([](flecs::iter& it, size_t, TargetHolder& h) {
                h.target.destruct();
            });
        """
        self.assertIn("stored-handle-without-stage", self._rules(bad))

        good = """
        world.system<TargetHolder>("Despawn")
            .each([](flecs::iter& it, size_t, TargetHolder& h) {
                h.target.stage(it).destruct();
            });
        """
        self.assertEqual(self._rules(good), [])

    def test_cached_vs_uncached_query_in_callback(self) -> None:
        bad = """
        world.system<Sensor>("Scan")
            .each([&](flecs::entity e, Sensor&) {
                auto q = world.query_builder<Position>().cached().build();
            });
        """
        self.assertIn("cached-query-in-callback", self._rules(bad))

        # Uncached C ecs_query inside a .run() callback is legal and must NOT trigger false positive
        good_c_uncached = """
        world.system<Sensor>("Scan")
            .run([](flecs::iter& it) {
                ecs_query_t* q = ecs_query(it.world(), { .terms = {{ ecs_id(Position) }} });
            });
        """
        self.assertEqual(self._rules(good_c_uncached), [])

    def test_monitor_and_detect_changes_rules(self) -> None:
        bad_mon = """
        world.observer<Position>().event(flecs::Monitor).event(flecs::OnSet).each([](Position&) {});
        """
        self.assertIn("monitor-mixed-events", self._rules(bad_mon))

        good_mon = """
        world.observer<const Position>("PosMonitor")
            .event(flecs::Monitor)
            .each([](flecs::iter& it, size_t, const Position&) {
                if (it.event() == flecs::OnAdd) {}
                else if (it.event() == flecs::OnRemove) {}
            });
        """
        self.assertEqual(self._rules(good_mon), [])

        bad_df = """
        struct Tag { static constexpr bool dont_fragment = true; };
        void setup(flecs::world& w) {
            w.observer<Tag>().event(flecs::Monitor).each([](Tag&) {});
        }
        """
        self.assertIn("monitor-with-dont-fragment-check", self._rules(bad_df))

        bad_dc = "auto q = world.query_builder<Position>().detect_changes().build();"
        self.assertIn("detect-changes-non-const", self._rules(bad_dc))

        good_dc = "auto q = world.query_builder<const Position>().detect_changes().build();"
        self.assertEqual(self._rules(good_dc), [])

    def test_run_pipeline_without_frame_begin(self) -> None:
        bad = "void tick(flecs::world& w, flecs::entity pip) { w.run_pipeline(pip, 0.016f); }"
        self.assertIn("run-pipeline-without-frame-begin", self._rules(bad))

        good = """
        void tick(flecs::world& w, flecs::entity pip) {
            w.frame_begin(0.016f);
            w.run_pipeline(pip, 0.016f);
            w.frame_end();
        }
        """
        self.assertEqual(self._rules(good), [])

    def test_v3_legacy_rules(self) -> None:
        cases = [
            ("auto f = world.filter_builder<Position>();", "v3-filter-api"),
            ("w.observer<P>().event(EcsUnSet);", "v3-unset-event"),
            ("w.component<Tag>().add(flecs::Union);", "v3-union-trait"),
            ("w.system<P>().no_readonly().each([](P&){});", "v3-no-readonly"),
            ("w.system<P>().iter([](flecs::iter& it, P* p) {});", "v3-iter-callback"),
            ("e.set_override<P>({1});", "v3-set-override"),
            ("const char* s = ecs_get_fullpath(w, e);", "v3-renamed-c-api"),
        ]
        for snippet, expected_rule in cases:
            with self.subTest(expected_rule=expected_rule):
                self.assertIn(expected_rule, self._rules(snippet))


class TestAuditScriptRules(unittest.TestCase):
    def _rules(self, script_text: str) -> list[str]:
        return [f.rule for f in audit.audit_flecs_script(Path("scene.flecs"), script_text)]

    def test_valid_v420_script(self) -> None:
        good = """
        module game.scene
        include "sub/common.flecs"
        using flecs.script

        @tree Parent
        prefab BaseWall {
            Height: {2}
        }

        template Wall {
            prop facade: template Facade = BrickFacade
            seg : facade {}
        }
        """
        self.assertEqual(self._rules(good), [])

    def test_header_order_and_include_path(self) -> None:
        bad_order = """
        using flecs.script
        module game.scene
        """
        self.assertIn("script-header-order", self._rules(bad_order))

        bad_inc = 'include "../secret.flecs"\n'
        self.assertIn("script-include-path", self._rules(bad_inc))

    def test_tree_placement_and_master_only_syntax(self) -> None:
        bad_tree = """
        ParentEntity {
            @tree Parent
            Position: {1, 2}
        }
        """
        self.assertIn("script-tree-inside-block", self._rules(bad_tree))

        bad_master = """
        template Wall {
            prop facade: value(Facade) = BrickFacade
            await next_frame()
        }
        """
        rules = self._rules(bad_master)
        self.assertEqual(rules.count("script-master-only-syntax"), 2)


class TestAuditCLI(unittest.TestCase):
    def test_json_and_fail_on(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            # Only MEDIUM finding (v3-no-readonly)
            med_file = tmp_path / "med.cpp"
            med_file.write_text("void f(flecs::world& w){ w.system<int>().no_readonly(); }", encoding="utf-8")

            r_json = subprocess.run(
                [sys.executable, "-B", str(SCRIPT_PATH), str(tmp_path), "--json", "--fail-on", "HIGH"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_json.returncode, 0, msg=r_json.stderr)
            data = json.loads(r_json.stdout)
            self.assertEqual(data["files_scanned"], 1)
            self.assertEqual(data["findings"][0]["rule"], "v3-no-readonly")

            r_med = subprocess.run(
                [sys.executable, "-B", str(SCRIPT_PATH), str(tmp_path), "--fail-on", "MEDIUM"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(r_med.returncode, 1)


class TestRepoIntegrity(unittest.TestCase):
    def test_plugin_manifest_schema(self) -> None:
        manifest_path = REPO_ROOT / "plugin.json"
        self.assertTrue(manifest_path.is_file())
        data = json.loads(manifest_path.read_text(encoding="utf-8"))
        allowed_keys = {
            "name",
            "displayName",
            "version",
            "description",
            "homepage",
            "repository",
            "suggestedPrompts",
        }
        self.assertTrue(set(data.keys()).issubset(allowed_keys), msg=f"Unexpected keys: {set(data.keys()) - allowed_keys}")
        self.assertEqual(data["name"], "flecs-agent-skills")
        self.assertEqual(data["version"], "0.2.1")

    def test_skills_frontmatter_and_links(self) -> None:
        skills_dir = REPO_ROOT / "skills"
        skill_dirs = sorted(p for p in skills_dir.iterdir() if p.is_dir())
        self.assertEqual(
            [p.name for p in skill_dirs],
            ["flecs-core-architect", "flecs-meta-script", "flecs-queries-systems", "flecs-review-ops"],
        )

        link_pat = re.compile(r"\[[^\]]+\]\(([^)#:\s]+(?:#[^)\s]+)?)\)")
        md_files = list((REPO_ROOT / "skills").rglob("*.md")) + [REPO_ROOT / "README.md", REPO_ROOT / "CHANGELOG.md"]

        for sdir in skill_dirs:
            skill_md = sdir / "SKILL.md"
            self.assertTrue(skill_md.is_file(), msg=f"Missing SKILL.md in {sdir}")
            txt = skill_md.read_text(encoding="utf-8")
            fm = re.match(r"^---\r?\n(.*?)\r?\n---", txt, re.DOTALL)
            self.assertIsNotNone(fm, msg=f"Missing YAML frontmatter in {skill_md}")
            fm_body = fm.group(1)
            self.assertRegex(fm_body, rf"(?m)^name:\s*{re.escape(sdir.name)}\s*$")
            self.assertRegex(fm_body, r"(?m)^description:\s*\S+")

        for md in md_files:
            content = md.read_text(encoding="utf-8")
            for m in link_pat.finditer(content):
                raw_target = m.group(1).split("#", 1)[0]
                if not raw_target:
                    continue
                resolved = (md.parent / raw_target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    msg=f"Broken link in {md.relative_to(REPO_ROOT)}: {raw_target}",
                )


if __name__ == "__main__":
    unittest.main()
