"""Black-box presentation checks using private stores and synthetic identities."""

from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "skills/orchestrate/scripts/orchestrate.py"


class RosterTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="estack-roster-test-")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.project = self.directory / "project"
        self.project.mkdir()
        self.state = self.project / ".estack"
        self.rosters = self.directory / "rosters"
        self.project_key = "synthetic-project"
        self.env = {"PATH": os.environ.get("PATH", os.defpath),
                    "HOME": str(self.directory / "home"),
                    "XDG_STATE_HOME": str(self.directory / "xdg-state"),
                    "XDG_CONFIG_HOME": str(self.directory / "xdg-config"),
                    "XDG_CACHE_HOME": str(self.directory / "xdg-cache"),
                    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
                    "GIT_TERMINAL_PROMPT": "0"}

    def process(self, *arguments, agent="root", cwd=None, state=None, extra_env=None,
                explicit_roster=True):
        command = [sys.executable, "-I", "-B", str(SCRIPT),
                   "--state-dir", str(state or self.state)]
        if explicit_roster:
            command += ["--roster-dir", str(self.rosters)]
        if self.project_key is not None:
            command += ["--project", self.project_key]
        if agent is not None:
            command += ["--agent", agent]
        process = subprocess.Popen(command + list(arguments), cwd=cwd or self.project,
                                   env=self.env | (extra_env or {}), stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.stop, process)
        return process

    @staticmethod
    def stop(process):
        if process.poll() is None:
            process.kill()
        process.communicate()

    def result(self, process, expected=0, stdin=""):
        stdout, stderr = process.communicate(stdin, timeout=20)
        self.assertEqual(process.returncode, expected, (stdout, stderr))
        self.assertEqual(stderr if expected == 0 else stdout, "")
        output = stdout if expected == 0 else stderr
        if expected == 2:
            self.assertTrue(output)
            return output
        return json.loads(output) if output else None

    def cli(self, *arguments, expected=0, stdin="", **options):
        return self.result(self.process(*arguments, **options), expected, stdin)

    def init(self, *presentation, **options):
        return self.cli("init", "--goal", "Coordinate fixture", "--scope", "Temporary files",
                        "--acceptance", "Verified child evidence", *presentation, **options)

    def root(self, **options):
        return self.init("--emoji", "🧵", "--role-name", "Conductor", "--family", "root",
                         "--purpose", "Coordinate project", "--assignment", "Project work", **options)

    def reserve(self, parent, *presentation, **options):
        return self.cli("reserve", parent["id"], "--generation", str(parent["generation"]),
                        "--outcome", "Deliver database change", "--scope", "Temporary files",
                        "--acceptance", "Verified behavior", "--next", "Inspect fixture",
                        *presentation, **options)

    def worker(self, parent, **options):
        return self.reserve(parent, "--role-name", "Threadkeeper", "--family", "implementation",
                            "--purpose", "Database integrity", "--assignment", "Migrations", **options)

    def claim(self, row, agent="worker", **options):
        return self.cli("claim", row["id"], "--generation", str(row["generation"]),
                        agent=agent, **options)

    def update(self, row, *arguments, **options):
        return self.cli("update", row["id"], "--generation", str(row["generation"]),
                        *arguments, agent=options.pop("agent", row["owner"]), **options)

    def close(self, row, parent=None):
        submitted = self.cli("submit", row["id"], "--generation", str(row["generation"]),
                             "--progress", "Complete", "--evidence", "Fixture checks passed",
                             agent=row["owner"])
        arguments = ["accept", submitted["id"], "--generation", str(submitted["generation"]),
                     "--evidence", "Reviewed fixture evidence"]
        if parent:
            arguments += ["--parent-generation", str(parent["generation"])]
        return self.cli(*arguments, agent=(parent or row)["owner"])

    def snapshot(self):
        return {str(path.relative_to(self.directory)): (path.read_bytes(), path.stat().st_mtime_ns)
                for path in self.directory.rglob("*") if path.is_file()}

    def test_roster_read_and_legacy_run_do_not_create_presentation_storage(self):
        before = self.snapshot()
        empty = self.cli("roster", agent=None)
        self.assertIsNone(empty["project"]["emoji"])
        self.assertEqual(empty["roles"], [])
        self.assertEqual(self.snapshot(), before)
        root = self.init()
        self.assertNotIn("presentation", root)
        self.assertNotIn("presentation", self.reserve(root))
        self.assertFalse(self.rosters.exists())

    def test_new_presented_run_preserves_legacy_task_records(self):
        legacy = self.init()
        child = self.claim(self.reserve(legacy))
        child = self.close(child, legacy)
        legacy = self.close(legacy)
        root = self.root()
        self.assertEqual(self.cli("show", legacy["id"])["task"], legacy)
        self.assertEqual(self.cli("show", child["id"])["task"], child)
        self.assertIn("presentation", root)

    def test_project_emoji_supports_sequences_and_rejects_text_or_changes(self):
        for index, emoji in enumerate(("⭐", "👩🏽‍💻", "🇨🇳", "1️⃣")):
            with self.subTest(emoji=emoji):
                self.project_key = "emoji-project-" + str(index)
                state = self.directory / ("emoji-state-" + str(index))
                root = self.init("--emoji", emoji, "--role-name", "Conductor", "--family", "root",
                                 "--purpose", "Coordinate project", state=state)
                title = self.cli("present", root["id"], state=state)["create"]["title"]
                self.assertTrue(title.startswith(emoji + " 🟣 Conductor · "))
        for index, emoji in enumerate(("thread", "🧵🧪", "🇨", "🧵\u202e")):
            with self.subTest(emoji=emoji):
                self.project_key = "invalid-project-" + str(index)
                state = self.directory / ("invalid-state-" + str(index))
                self.init("--emoji", emoji, "--role-name", "Conductor", "--family", "root",
                          "--purpose", "Coordinate project", state=state, expected=1)
                self.assertFalse(state.exists())
        self.project_key = "synthetic-project"
        root = self.root()
        before = self.snapshot()
        self.init("--emoji", "🧪", "--role", root["presentation"]["role"]["id"],
                  state=self.directory / "conflicting-emoji", expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_roles_survive_runs_new_owners_and_separate_working_directories(self):
        first_root = self.root()
        child = self.claim(self.worker(first_root))
        role = child["presentation"]["role"]
        self.close(child, first_root)
        self.close(first_root)
        elsewhere = self.directory / "another-checkout"
        elsewhere.mkdir()
        second = self.init("--role", first_root["presentation"]["role"]["id"],
                           agent="new-root", cwd=elsewhere)
        reused = self.reserve(second, "--role-name", "New model name", "--family", "implementation",
                              "--purpose", "  ＤＡＴＡＢＡＳＥ   INTEGRITY  ",
                              agent="new-root", cwd=elsewhere)
        claimed = self.claim(reused, agent="new-worker", cwd=elsewhere)
        self.assertEqual(claimed["presentation"]["role"], role)
        self.assertEqual(second["presentation"]["project"], first_root["presentation"]["project"])
        self.assertEqual(len(self.cli("roster", cwd=elsewhere)["roles"]), 2)
        plan = self.cli("present", claimed["id"])
        self.assertEqual(plan["create"]["labels"]["estack.run"], second["id"])
        self.assertNotEqual(second["id"], first_root["id"])

    def test_default_identity_shares_git_common_directory(self):
        self.project_key = None
        common = self.project / ".git"
        (common / "objects").mkdir(parents=True)
        (common / "refs").mkdir()
        (common / "HEAD").write_text("ref: refs/heads/main\n")
        root = self.root()
        worktree = self.directory / "worktree"
        worktree.mkdir()
        metadata = common / "worktrees" / "fixture"
        metadata.mkdir(parents=True)
        (metadata / "HEAD").write_text("ref: refs/heads/fixture\n")
        (metadata / "commondir").write_text("../..\n")
        (metadata / "gitdir").write_text(str(worktree / ".git") + "\n")
        (worktree / ".git").write_text("gitdir: " + str(metadata) + "\n")
        roster = self.cli("roster", cwd=worktree, state=worktree / ".estack")
        self.assertEqual(roster["project"], root["presentation"]["project"])
        self.assertEqual(roster["roles"], [root["presentation"]["role"]])
        self.assertFalse((worktree / ".estack").exists())

    def test_explicit_identity_and_environment_share_separate_project_states(self):
        root = self.root()
        elsewhere = self.directory / "umbrella-child"
        elsewhere.mkdir()
        self.project_key = None
        second = self.init("--role", root["presentation"]["role"]["id"],
                           state=elsewhere / ".estack", cwd=elsewhere, explicit_roster=False,
                           extra_env={"ESTACK_PROJECT": "synthetic-project",
                                      "ESTACK_ROSTER_DIR": str(self.rosters)})
        self.assertEqual(second["presentation"]["project"], root["presentation"]["project"])
        self.assertEqual(second["presentation"]["role"], root["presentation"]["role"])

    def test_binding_requires_trusted_roster_base_and_matching_explicit_project(self):
        root = self.root()
        before = self.snapshot()
        self.worker(root, explicit_roster=False, expected=1)
        self.cli("roster", explicit_roster=False, expected=1)
        self.assertEqual(self.cli("show", root["id"], explicit_roster=False)["task"], root)
        self.assertIn("create", self.cli("present", root["id"], explicit_roster=False))
        self.project_key = "different-project"
        self.worker(root, expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_tampered_stored_roster_path_cannot_redirect_a_write(self):
        root = self.root()
        unrelated = self.directory / "unrelated.sqlite3"
        unrelated.write_bytes(b"Unrelated file must stay unchanged")
        presentation = root["presentation"] | {"roster_path": str(unrelated)}
        with closing(sqlite3.connect(self.state / "state.sqlite3")) as db, db:
            db.execute("UPDATE presentations SET data = ? WHERE task = ?",
                       (json.dumps(presentation), root["id"]))
        before = self.snapshot()
        self.worker(root, expected=1)
        self.cli("roster", expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_symlinked_roster_file_is_rejected_without_touching_its_target(self):
        root = self.root()
        path = Path(root["presentation"]["roster_path"])
        target = self.directory / "relocated.sqlite3"
        path.rename(target)
        path.symlink_to(target)
        before = self.snapshot()
        self.worker(root, expected=1)
        self.cli("roster", expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_common_palette_and_custom_family(self):
        root = self.root()
        self.assertEqual(root["presentation"]["role"]["color"], "🟣")
        for family, color in (("implementation", "🔵"), ("verification", "🟢"),
                              ("investigation", "🟡"), ("general", "⚪")):
            with self.subTest(family=family):
                row = self.reserve(root, "--role-name", family.title(), "--family", family,
                                   "--purpose", family + " purpose")
                self.assertEqual(row["presentation"]["role"]["color"], color)
        for color in ("🔴", "🟠", "🟤", "⚫"):
            with self.subTest(color=color):
                row = self.reserve(root, "--role-name", "Designer " + color,
                                   "--family", "design", "--purpose", "Design " + color,
                                   "--color", color)
                self.assertEqual(row["presentation"]["role"]["color"], color)

    def test_invalid_colors_and_root_family_are_rejected_without_mutation(self):
        root = self.root()
        invalid = [("design", "🟣"), ("design", "🔵"), ("design", "purple"),
                   ("Bad Family", "🔴"), ("implementation", "🔴"), ("root", "🟣")]
        before = self.snapshot()
        for family, color in invalid:
            with self.subTest(family=family, color=color):
                self.reserve(root, "--role-name", "Imposter", "--family", family,
                             "--purpose", "Invalid responsibility", "--color", color, expected=1)
                self.assertEqual(self.snapshot(), before)
        self.reserve(root, "--role", root["presentation"]["role"]["id"], expected=1)
        self.reserve(root, "--role-name", "Designer", "--family", "design",
                     "--purpose", "Design project", expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_duplicate_names_and_conflicting_purposes_are_rejected(self):
        root = self.root()
        self.worker(root)
        before = self.snapshot()
        conflicts = [(" ＴＨＲＥＡＤＫＥＥＰＥＲ ", "implementation", "Another purpose", []),
                     ("Another name", "verification", "Database integrity", []),
                     ("Another name", "implementation", "Database integrity", ["--color", "🔴"])]
        for name, family, purpose, color in conflicts:
            with self.subTest(name=name, family=family):
                self.reserve(root, "--role-name", name, "--family", family,
                             "--purpose", purpose, *color, expected=1)
                self.assertEqual(self.snapshot(), before)

    def test_parallel_role_creation_reuses_one_role_with_concurrent_occupants(self):
        root = self.root()
        arguments = ["reserve", root["id"], "--generation", str(root["generation"]),
                     "--outcome", "Concurrent work", "--scope", "Temporary files",
                     "--acceptance", "Reviewed result", "--next", "Check fixture",
                     "--family", "verification", "--purpose", "Review database behavior"]
        processes = [self.process(*arguments, "--role-name", "Skeptic " + str(index))
                     for index in range(5)]
        rows = [self.result(process) for process in processes]
        self.assertEqual(len({row["presentation"]["role"]["id"] for row in rows}), 1)
        self.assertEqual(len({row["presentation"]["role"]["name"] for row in rows}), 1)
        claims = [self.process("claim", row["id"], "--generation", str(row["generation"]),
                               agent="worker-" + str(index)) for index, row in enumerate(rows)]
        claimed = [self.result(process) for process in claims]
        self.assertEqual(len({row["owner"] for row in claimed}), 5)
        self.assertEqual(len(self.cli("roster")["roles"]), 2)

    def test_parallel_independent_runs_share_one_role_without_lock_failures(self):
        roots = []
        for index in range(6):
            state = self.directory / ("independent-state-" + str(index))
            roots.append((state, self.root(state=state)))
        processes = []
        for index, (state, root) in enumerate(roots):
            processes.append(self.process(
                "reserve", root["id"], "--generation", str(root["generation"]),
                "--outcome", "Parallel verification", "--scope", "Temporary files",
                "--acceptance", "Reviewed result", "--next", "Check fixture",
                "--role-name", "Skeptic " + str(index), "--family", "verification",
                "--purpose", "Cross-run verification", state=state))
        rows = [self.result(process) for process in processes]
        self.assertEqual(len({row["presentation"]["role"]["id"] for row in rows}), 1)
        for index, ((state, root), row) in enumerate(zip(roots, rows)):
            claimed = self.claim(row, agent="independent-owner-" + str(index), state=state)
            recovered = self.cli("show", row["id"], state=state)["task"]
            self.assertEqual(recovered, claimed)
            self.assertEqual(claimed["parent"], root["id"])
            labels = self.cli("present", row["id"], state=state)["create"]["labels"]
            self.assertEqual(labels["estack.run"], root["id"])
        self.assertEqual(len(self.cli("roster", state=roots[0][0])["roles"]), 2)

    def test_labels_and_title_use_snapshot_without_changing_authority(self):
        root = self.root()
        reserved = self.worker(root)
        before = self.snapshot()
        plan = self.cli("present", reserved["id"], "--current-name", "")
        self.assertEqual(plan["create"]["title"], "🧵 🔵 Threadkeeper · Migrations")
        expected_labels = {"estack.project": root["presentation"]["project"]["id"],
                           "estack.role": reserved["presentation"]["role"]["id"],
                           "estack.family": "implementation", "estack.run": root["id"],
                           "estack.task": reserved["id"]}
        self.assertEqual(plan["create"]["labels"], expected_labels)
        self.assertEqual(plan["update"]["labels"], expected_labels)
        self.assertTrue(plan["rename"])
        self.assertEqual(self.snapshot(), before)
        self.claim(reserved, agent="root", expected=1)
        child = self.claim(reserved)
        self.assertEqual(child["presentation"], reserved["presentation"])
        self.assertEqual(child["parent"], root["id"])
        self.update(child, "--assignment", "Review", agent="stranger", expected=1)
        self.update(child, "--assignment", "Review",
                    extra_env={"PASEO_AGENT_ID": "stranger"}, expected=1)
        parent_role = self.reserve(child, "--role-name", "Skeptic", "--family", "verification",
                                   "--purpose", "Verify changes", agent="worker")
        self.assertEqual(parent_role["parent"], child["id"])
        self.assertEqual(parent_role["presentation"]["role"]["color"], "🟢")

    def test_manual_names_and_repeated_updates_respect_acknowledged_title(self):
        child = self.claim(self.worker(self.root()))
        title = self.cli("present", child["id"])["create"]["title"]
        for arguments in ([], ["--current-name", "User chosen name"], ["--current-name", title]):
            plan = self.cli("present", child["id"], *arguments)
            self.assertFalse(plan["rename"])
            self.assertNotIn("name", plan["update"])
        acknowledged = self.update(child, "--applied-title", title)
        self.assertEqual(acknowledged["generation"], child["generation"])
        self.assertEqual(acknowledged["presentation"]["applied_title"], title)
        self.assertEqual(acknowledged["presentation"]["applied_by"], child["owner"])
        self.assertEqual(acknowledged["presentation"]["applied_generation"], child["generation"])
        changed = self.update(child, "--assignment", "Rollback checks")
        plan = self.cli("present", child["id"], "--current-name", title)
        self.assertTrue(plan["rename"])
        self.assertEqual(plan["update"]["name"], "🧵 🔵 Threadkeeper · Rollback checks")
        self.update(changed, "--applied-title", plan["update"]["name"])
        again = self.cli("present", child["id"], "--current-name", plan["update"]["name"])
        self.assertFalse(again["rename"])
        self.assertNotIn("name", again["update"])
        manual = self.cli("present", child["id"], "--current-name", "🧵 🔵 My manual title")
        self.assertFalse(manual["rename"])
        self.assertNotIn("name", manual["update"])

    def test_title_acknowledgment_is_fenced_by_owner_generation_and_rendered_value(self):
        root = self.root()
        child = self.claim(self.worker(root))
        title = self.cli("present", child["id"])["create"]["title"]
        before = self.snapshot()
        self.update(child, "--applied-title", "Unrelated title", expected=1)
        self.update(child, "--applied-title", title, agent="stranger", expected=1)
        self.update(child | {"generation": 1}, "--applied-title", title, expected=1)
        self.assertEqual(self.snapshot(), before)
        self.update(child, "--applied-title", title)
        transferred = self.cli("reassign", child["id"], "--generation", str(child["generation"]),
                               "--parent-generation", str(root["generation"]),
                               "--to", "replacement", "--reason", "Synthetic owner transfer")
        self.assertEqual(transferred["presentation"]["role"], child["presentation"]["role"])
        self.update(child, "--applied-title", title, expected=1)
        self.update(transferred, "--assignment", "New assignment")
        plan = self.cli("present", child["id"], "--current-name", title, agent="replacement")
        self.assertFalse(plan["rename"])
        self.assertNotIn("name", plan["update"])
        restored = self.cli("reassign", child["id"], "--generation", str(transferred["generation"]),
                            "--parent-generation", str(root["generation"]),
                            "--to", "worker", "--reason", "Return to original owner")
        self.assertGreater(restored["generation"], child["generation"])
        plan = self.cli("present", child["id"], "--current-name", title, agent="worker")
        self.assertFalse(plan["rename"])
        self.assertNotIn("name", plan["update"])

    def test_returning_root_can_replace_its_latest_acknowledged_title(self):
        root = self.root()
        title = self.cli("present", root["id"])["create"]["title"]
        self.update(root, "--applied-title", title)
        self.close(self.claim(self.worker(root)), root)
        self.close(root)
        returning = self.init("--role", root["presentation"]["role"]["id"],
                              "--assignment", "Next project goal")
        before = self.snapshot()
        plan = self.cli("present", returning["id"], "--current-name", title)
        self.assertTrue(plan["rename"])
        self.assertEqual(plan["update"]["name"], "🧵 🟣 Conductor · Next project goal")
        self.assertNotIn("applied_title", self.cli("show", returning["id"])["task"]["presentation"])
        manual = self.cli("present", returning["id"], "--current-name", "Edited by user")
        self.assertFalse(manual["rename"])
        self.assertEqual(self.snapshot(), before)

    def test_returning_root_does_not_reuse_another_owners_acknowledgment(self):
        root = self.root()
        title = self.cli("present", root["id"])["create"]["title"]
        self.update(root, "--applied-title", title)
        self.close(self.claim(self.worker(root)), root)
        self.close(root)
        returning = self.init("--role", root["presentation"]["role"]["id"],
                              "--assignment", "New owner goal", agent="new-root")
        plan = self.cli("present", returning["id"], "--current-name", title, agent="new-root")
        self.assertFalse(plan["rename"])
        self.assertNotIn("name", plan["update"])

    def test_returning_root_does_not_skip_an_intervening_unpresented_run(self):
        root = self.root()
        title = self.cli("present", root["id"])["create"]["title"]
        self.update(root, "--applied-title", title)
        self.close(self.claim(self.worker(root)), root)
        self.close(root)
        middle = self.init()
        self.close(self.claim(self.reserve(middle)), middle)
        self.close(middle)
        returning = self.init("--role", root["presentation"]["role"]["id"],
                              "--assignment", "Third goal")
        plan = self.cli("present", returning["id"], "--current-name", title)
        self.assertFalse(plan["rename"])
        self.assertNotIn("name", plan["update"])

    def test_acknowledgment_without_generation_is_unknown(self):
        child = self.claim(self.worker(self.root()))
        title = self.cli("present", child["id"])["create"]["title"]
        row = self.update(child, "--applied-title", title)
        old_acknowledgment = row["presentation"].copy()
        old_acknowledgment.pop("applied_generation", None)
        with closing(sqlite3.connect(self.state / "state.sqlite3")) as db, db:
            db.execute("UPDATE presentations SET data = ? WHERE task = ?",
                       (json.dumps(old_acknowledgment), child["id"]))
        self.update(child, "--assignment", "New assignment")
        plan = self.cli("present", child["id"], "--current-name", title)
        self.assertFalse(plan["rename"])
        self.assertNotIn("name", plan["update"])

    def test_titles_limit_utf16_and_preserve_project_and_role_identity(self):
        root = self.root()
        for index, assignment in enumerate(("🧪" * 100, "数据库检查" * 30, "e\u0301" * 100,
                                             "👩‍💻" * 30)):
            with self.subTest(assignment=index):
                row = self.reserve(root, "--role-name", "Skeptic", "--family", "verification",
                                   "--purpose", "Verify database", "--assignment", assignment)
                title = self.cli("present", row["id"])["create"]["title"]
                self.assertTrue(title.startswith("🧵 🟢 Skeptic · "))
                self.assertLessEqual(len(title.encode("utf-16-le")) // 2, 60)
                self.assertEqual(title.encode("utf-8").decode("utf-8"), title)

    def test_invalid_display_text_is_rejected_without_changing_stores(self):
        root = self.root()
        child = self.claim(self.worker(root))
        before = self.snapshot()
        for assignment in ("", "x\nInjected", "x\x1b[31m", "x\u202e", "🧪" * 121):
            with self.subTest(assignment=repr(assignment)):
                self.update(child, "--assignment", assignment, expected=2 if not assignment else 1)
                self.assertEqual(self.snapshot(), before)
        self.reserve(root, "--role-name", "🧪" * 13, "--family", "general",
                     "--purpose", "Long role name", expected=1)
        self.assertEqual(self.snapshot(), before)

    def test_hook_remains_silent_unbound_read_only_and_free_of_roster_text(self):
        marker = "UNTRUSTED-ROSTER-TEXT"
        root = self.init("--emoji", "🧵", "--role-name", marker, "--family", "root",
                         "--purpose", marker, "--assignment", marker)
        child = self.claim(self.reserve(root, "--role-name", "Other " + marker[:12],
                                        "--family", "general", "--purpose", marker + " child",
                                        "--assignment", marker))
        before = self.snapshot()
        event = json.dumps({"hook_event_name": "SessionStart"})
        output = self.cli("hook", agent="worker", stdin=event)
        text = output["hookSpecificOutput"]["additionalContext"]
        self.assertIn(child["id"], text)
        self.assertNotIn(marker, text)
        self.assertNotIn(child["presentation"]["role"]["name"], text)
        self.assertNotIn("unique root", text)
        self.assertIsNone(self.cli("hook", agent="unbound", stdin=event))
        self.assertEqual(self.snapshot(), before)


if __name__ == "__main__":
    unittest.main()
