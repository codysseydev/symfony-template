"""Rule copies: template/.ai/rules/ must match template/scripts/rules-manifest.json and the pinned Kanon commit.

Without network or a checkout the tests run `template/scripts/sync-rules.py --check`, which compares every
copy and every Kanon skill file with the manifest globs and sha256. With KANON_SKILLS_DIR set to a git checkout of
codysseydev/codyssey-skills that has the pinned commit, one more test compares every copy and skill file with its
source at that commit. The unit tests build a fake source repository with two commits in a temp directory and need
neither.
    python3 -m unittest tests.test_rules_drift -v
    KANON_SKILLS_DIR=/path/to/codyssey-skills python3 -m unittest tests.test_rules_drift -v"""
import contextlib, importlib.util, io, json, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "template", "scripts", "sync-rules.py")
MANIFEST = os.path.join(REPO, "template", "scripts", "rules-manifest.json")
INDEX = os.path.join(REPO, "template", ".ai", "rules", "index.md")

spec = importlib.util.spec_from_file_location("sync_rules", SCRIPT)
sync_rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_rules)


def manifest():
    with open(MANIFEST, encoding="utf-8") as f:
        return json.load(f)


def offline_env(**extra):
    env = {k: v for k, v in os.environ.items() if k != "KANON_SKILLS_DIR"}
    env.update(extra)
    return env


class RulesDriftTest(unittest.TestCase):
    def test_manifest_shape(self):
        doc = manifest()
        self.assertEqual("codysseydev/codyssey-skills", doc["source"]["repository"])
        self.assertRegex(doc["source"]["commit"], r"^[0-9a-f]{40}$")
        files = [r["file"] for r in doc["rules"]]
        self.assertEqual(len(files), len(set(files)), "manifest lists a file twice")
        for rule in doc["rules"]:
            self.assertRegex(rule["sha256"], r"^[0-9a-f]{64}$", rule["file"])
            self.assertTrue(rule["source"].startswith("kanon/"), rule["file"])
            self.assertTrue(rule["paths"], rule["file"])

    def test_manifest_skill_lock_shape(self):
        skills = manifest()["skills"]
        self.assertEqual("symfony", skills["stack"])
        files = skills["files"]
        self.assertEqual(sorted(files), list(files), "skill files are not sorted")
        self.assertEqual({"symfony-kanon", "kanon-pr-audit", "core-kanon", "php-kanon"}, {p.split("/")[0] for p in files})
        for path, digest in files.items():
            self.assertRegex(digest, r"^[0-9a-f]{64}$", path)
            self.assertNotIn(".test.mjs", path)
            self.assertNotIn("fixtures/", path)
            self.assertNotIn("tests/", path)
        for path in ("symfony-kanon/SKILL.md", "kanon-pr-audit/scripts/findings.mjs", "core-kanon/references/core.md",
                     "php-kanon/references/php-core.md"):
            self.assertIn(path, files)

    def test_copies_match_the_manifest(self):
        run = subprocess.run([sys.executable, SCRIPT, "--check"], capture_output=True, text=True, env=offline_env())
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    def test_check_needs_no_git_and_so_no_network(self):
        with tempfile.TemporaryDirectory() as empty:
            run = subprocess.run([sys.executable, SCRIPT, "--check"], capture_output=True, text=True,
                                 env=offline_env(PATH=empty))
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    @unittest.skipUnless(os.environ.get("KANON_SKILLS_DIR"),
                         "KANON_SKILLS_DIR is not set: skipping the comparison with the source at the pinned commit")
    def test_copies_equal_the_source_at_the_pinned_commit(self):
        repo = os.path.abspath(os.environ["KANON_SKILLS_DIR"])
        commit = manifest()["source"]["commit"]
        if not sync_rules.has_commit(repo, commit):
            self.skipTest(f"{repo} does not have the pinned commit {commit}: fetch it there to run this test")
        self.assertEqual([], sync_rules.source_problems(repo))

    def test_index_has_one_row_per_manifest_entry(self):
        files = [r["file"] for r in manifest()["rules"]]
        with open(INDEX, encoding="utf-8") as f:
            rows = re.findall(r"\| \.ai/rules/([^ |]+) \|", f.read())
        self.assertEqual(sorted(files), sorted(rows), "index.md rows and manifest entries differ")
        self.assertEqual(len(rows), len(set(rows)), "index.md lists a rule file twice")


class SyncRulesTest(unittest.TestCase):
    """Runs the script's functions against a fake source repository with two commits."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = os.path.join(self.tmp.name, "src")
        self.rules = os.path.join(self.tmp.name, "rules")
        self.manifest_path = os.path.join(self.tmp.name, "manifest.json")
        self.skills = os.path.join(self.tmp.name, "skills")
        os.makedirs(os.path.join(self.src, "kanon"))
        os.makedirs(self.rules)
        self.write(self.rules, "index.md", "# Index\n")
        self.git("init", "--quiet")
        self.write(self.src, "kanon/a.md", "# A\r\n\nBody A.\n")
        self.write(self.src, "kanon/b.md", "# B\n\nBody B.\n")
        self.write(self.src, "playbooks/scripts/stack-sets.json", json.dumps({
            "exclude": {"dirs": ["tests", "fixtures"], "suffixes": [".test.mjs"]},
            "stacks": {
                "base": {"skills": ["alpha"], "siblings": ["shared"]},
                "web": {"extends": "base", "skills": ["beta"], "siblings": ["shared", "gamma"]},
            }}))
        for name in ("alpha/SKILL.md", "alpha/references/fixtures.md", "alpha/scripts/run.mjs", "alpha/scripts/run.test.mjs",
                     "alpha/scripts/fixtures/x.json", "alpha/tests/t.md", "beta/SKILL.md", "gamma/SKILL.md",
                     "shared/references/s.md", "other/SKILL.md"):
            self.write(self.src, "kanon/" + name, f"{name}\r\nbody\n")
        self.first = self.commit("first")
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump({"source": {"repository": "owner/source", "commit": self.first}, "rules": [
                {"file": "a.md", "source": "kanon/a.md", "paths": ["{{PRODUCT_NAMESPACE}}/**", "Framework/**"]},
                {"file": "b.md", "source": "kanon/b.md", "paths": ["tests/**"]},
            ], "skills": {"stack": "web", "files": {}}}, f)
        _, problems = self.sync(self.first, update=True)
        self.assertEqual([], problems)

    def git(self, *args):
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
             "-c", "core.autocrlf=false", *args],
            cwd=self.src, check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, message):
        self.git("add", "-A")
        self.git("commit", "--quiet", "-m", message)
        return self.git("rev-parse", "HEAD")

    def write(self, root, name, text):
        os.makedirs(os.path.dirname(os.path.join(root, name)), exist_ok=True)
        with open(os.path.join(root, name), "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def read(self, name):
        with open(os.path.join(self.rules, name), "rb") as f:
            return f.read()

    def tree(self, root):
        found = {}
        for base, _, names in os.walk(root):
            for n in names:
                with open(os.path.join(base, n), "rb") as f:
                    found[os.path.relpath(os.path.join(base, n), root)] = f.read()
        return found

    def snapshot(self):
        with open(self.manifest_path, "rb") as f:
            return f.read(), self.tree(self.rules), self.tree(self.skills)

    def sync(self, commit, update=False):
        return sync_rules.sync(self.src, commit, self.rules, self.manifest_path, update=update, skills_dir=self.skills)

    def skill(self, path):
        with open(os.path.join(self.skills, path), "rb") as f:
            return f.read()

    def doc(self):
        return sync_rules.load_manifest(self.manifest_path)

    def check(self):
        return sync_rules.check(self.rules, self.doc(), self.skills)

    def restore(self):
        return self.sync(self.first)

    def move_source(self):
        self.write(self.src, "kanon/a.md", "# A\n\nNew body.\n")
        return self.commit("second")

    def test_clean(self):
        self.assertEqual([], self.check())
        self.assertEqual([], sync_rules.source_problems(self.src, self.rules, self.doc(), self.skills))

    def test_copy_is_the_header_plus_the_source_bytes(self):
        self.assertEqual(b'---\npaths:\n  - "{{PRODUCT_NAMESPACE}}/**"\n  - "Framework/**"\n---\n\n# A\r\n\nBody A.\n',
                         self.read("a.md"))

    def test_missing_copy(self):
        os.remove(os.path.join(self.rules, "b.md"))
        self.assertEqual(["b.md: missing"], self.check())

    def test_changed_body(self):
        with open(os.path.join(self.rules, "a.md"), "ab") as f:
            f.write(b"edit\n")
        self.assertEqual(["a.md: body differs from the manifest sha256"], self.check())

    def test_changed_globs(self):
        doc = self.doc()
        doc["rules"][1]["paths"] = ["tests/**", "database/**"]
        self.assertEqual(["b.md: paths header differs from the manifest paths"],
                         sync_rules.check(self.rules, doc, self.skills))

    def test_stray_file(self):
        self.write(self.rules, "extra.md", "# Extra\n")
        self.assertEqual(["extra.md: in .ai/rules/ but not in the manifest"], self.check())

    def test_local_rule_is_ignored_and_survives_sync_byte_identical(self):
        self.write(self.rules, "local-foo.md", "# Local\r\n\nProduct decision.\n")
        os.remove(os.path.join(self.rules, "a.md"))
        _, problems = self.restore()
        self.assertEqual([], problems)
        self.assertEqual(b"# Local\r\n\nProduct decision.\n", self.read("local-foo.md"))
        self.assertEqual([], self.check())

    def test_check_writes_nothing(self):
        self.write(self.rules, "a.md", "edited\n")
        os.remove(os.path.join(self.rules, "b.md"))
        before = self.snapshot()
        self.assertEqual(2, len(self.check()))
        sync_rules.source_problems(self.src, self.rules, self.doc(), self.skills)
        self.assertEqual(before, self.snapshot())

    def test_sync_repairs_from_the_pinned_commit_after_the_source_moved(self):
        want = self.snapshot()
        self.move_source()
        self.write(self.src, "kanon/b.md", "# Uncommitted\n")
        self.write(self.rules, "a.md", "edited\n")
        os.remove(os.path.join(self.rules, "b.md"))
        notes, problems = self.restore()
        self.assertEqual([], problems)
        self.assertEqual(["updated a.md", "updated b.md"], notes)
        self.assertEqual(want, self.snapshot())

    def test_sync_refuses_a_source_that_does_not_hash_as_recorded(self):
        doc = self.doc()
        doc["rules"][0]["sha256"] = "0" * 64
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        self.write(self.rules, "a.md", "edited\n")
        _, problems = self.restore()
        self.assertEqual(1, len(problems))
        self.assertIn("does not match the manifest sha256", problems[0])
        self.assertEqual(b"edited\n", self.read("a.md"))

    def test_update_moves_the_pin_and_hashes(self):
        old = self.doc()
        second = self.move_source()
        _, problems = self.sync(second, update=True)
        self.assertEqual([], problems)
        new = self.doc()
        self.assertEqual({"repository": "owner/source", "commit": second}, new["source"])
        self.assertNotEqual(old["rules"][0]["sha256"], new["rules"][0]["sha256"])
        self.assertEqual(old["rules"][1], new["rules"][1])
        self.assertEqual(old["rules"][0]["paths"], new["rules"][0]["paths"])
        self.assertTrue(self.read("a.md").endswith(b"New body.\n"))
        self.assertEqual([], self.check())

    def test_update_with_a_missing_source_changes_nothing(self):
        self.git("rm", "--quiet", "kanon/b.md")
        second = self.move_source()
        before = self.snapshot()
        notes, problems = self.sync(second, update=True)
        self.assertEqual([], notes)
        self.assertEqual([f"b.md: source kanon/b.md not found at {second[:12]}"], problems)
        self.assertEqual(before, self.snapshot())

    SET = ["alpha/SKILL.md", "alpha/references/fixtures.md", "alpha/scripts/run.mjs", "beta/SKILL.md", "gamma/SKILL.md",
           "shared/references/s.md"]

    def test_skill_set_follows_extends_siblings_and_both_exclusions(self):
        files, problems = sync_rules.resolve_skills(self.src, self.first, "web")
        self.assertEqual([], problems)
        self.assertEqual(self.SET, sorted(files))
        self.assertEqual(b"beta/SKILL.md\r\nbody\n", files["beta/SKILL.md"])
        files, _ = sync_rules.resolve_skills(self.src, self.first, "base")
        self.assertEqual(["alpha/SKILL.md", "alpha/references/fixtures.md", "alpha/scripts/run.mjs", "shared/references/s.md"],
                         sorted(files))

    def test_skill_files_are_copied_byte_for_byte_and_locked_sorted(self):
        self.assertEqual(self.SET, sorted(self.tree(self.skills)))
        self.assertEqual(b"alpha/SKILL.md\r\nbody\n", self.skill("alpha/SKILL.md"))
        files = self.doc()["skills"]["files"]
        self.assertEqual(self.SET, list(files))
        self.assertEqual(sync_rules.sha256(self.skill("beta/SKILL.md")), files["beta/SKILL.md"])

    def test_missing_changed_and_stray_skill_files(self):
        os.remove(os.path.join(self.skills, "beta/SKILL.md"))
        with open(os.path.join(self.skills, "alpha/SKILL.md"), "ab") as f:
            f.write(b"edit\n")
        self.write(self.skills, "gamma/extra.md", "x\n")
        self.write(self.skills, "alpha/scripts/run.test.mjs", "x\n")
        self.assertEqual([
            ".claude/skills/alpha/SKILL.md: body differs from the manifest sha256",
            ".claude/skills/beta/SKILL.md: missing",
            ".claude/skills/alpha/scripts/run.test.mjs: in a managed skill folder but not in the manifest",
            ".claude/skills/gamma/extra.md: in a managed skill folder but not in the manifest",
        ], self.check())

    def test_product_skill_folder_is_ignored_and_survives_sync(self):
        os.makedirs(os.path.join(self.skills, "mine"))
        self.write(self.skills, "mine/SKILL.md", "# Mine\n")
        shutil.rmtree(os.path.join(self.skills, "beta"))
        self.assertEqual([".claude/skills/beta/SKILL.md: missing"], self.check())
        _, problems = self.restore()
        self.assertEqual([], problems)
        self.assertEqual(b"# Mine\n", self.skill("mine/SKILL.md"))
        self.assertEqual([], self.check())

    def test_sync_restores_skill_files_from_the_pin_after_the_source_moved(self):
        want = self.snapshot()
        self.write(self.src, "kanon/alpha/SKILL.md", "moved\n")
        self.commit("second")
        self.write(self.skills, "alpha/SKILL.md", "edited\n")
        os.remove(os.path.join(self.skills, "gamma/SKILL.md"))
        notes, problems = self.restore()
        self.assertEqual([], problems)
        self.assertEqual(["updated .claude/skills/alpha/SKILL.md", "updated .claude/skills/gamma/SKILL.md"], notes)
        self.assertEqual(want, self.snapshot())

    def test_sync_refuses_a_skill_file_that_does_not_hash_as_recorded(self):
        doc = self.doc()
        doc["skills"]["files"]["beta/SKILL.md"] = "0" * 64
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        self.write(self.skills, "beta/SKILL.md", "edited\n")
        _, problems = self.restore()
        self.assertEqual(1, len(problems))
        self.assertIn(".claude/skills/beta/SKILL.md", problems[0])
        self.assertIn("does not match the manifest sha256", problems[0])
        self.assertEqual(b"edited\n", self.skill("beta/SKILL.md"))

    def test_update_adds_changes_and_removes_skill_files(self):
        self.write(self.skills, "shared/references/s.md", "edited by the product\n")
        self.git("rm", "--quiet", "kanon/alpha/scripts/run.mjs", "kanon/shared/references/s.md")
        self.write(self.src, "kanon/shared/references/t.md", "new\n")
        self.write(self.src, "kanon/alpha/SKILL.md", "changed\n")
        second = self.commit("second")
        notes, problems = self.sync(second, update=True)
        self.assertEqual(1, len(problems), problems)
        self.assertIn(".claude/skills/shared/references/s.md", problems[0])
        self.assertIn("edited", problems[0])
        self.assertIn("removed .claude/skills/alpha/scripts/run.mjs", notes)
        self.assertFalse(os.path.exists(os.path.join(self.skills, "alpha/scripts")))
        self.assertEqual(b"changed\n", self.skill("alpha/SKILL.md"))
        self.assertEqual(b"new\n", self.skill("shared/references/t.md"))
        self.assertEqual(b"edited by the product\n", self.skill("shared/references/s.md"))
        files = self.doc()["skills"]["files"]
        self.assertEqual(["alpha/SKILL.md", "alpha/references/fixtures.md", "beta/SKILL.md", "gamma/SKILL.md",
                          "shared/references/t.md"], list(files))

    def test_update_never_deletes_an_unlisted_file(self):
        self.write(self.skills, "alpha/own.md", "mine\n")
        _, problems = self.sync(self.first, update=True)
        self.assertEqual([".claude/skills/alpha/own.md: in a managed skill folder but not in the manifest"], problems)
        self.assertEqual(b"mine\n", self.skill("alpha/own.md"))

    def test_update_writes_nothing_for_an_unknown_stack_or_a_bad_set(self):
        doc = self.doc()
        doc["skills"]["stack"] = "nope"
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        self.write(self.src, "kanon/a.md", "# A\n\nNew body.\n")
        second = self.commit("second")
        before = self.snapshot()
        notes, problems = self.sync(second, update=True)
        self.assertEqual([], notes)
        self.assertEqual(1, len(problems))
        self.assertIn("nope", problems[0])
        self.assertEqual(before, self.snapshot())

    def test_update_writes_nothing_when_a_skill_folder_has_no_files_left(self):
        self.git("rm", "--quiet", "kanon/gamma/SKILL.md")
        self.write(self.src, "kanon/gamma/tests/t.md", "x\n")
        self.write(self.src, "kanon/a.md", "# A\n\nNew body.\n")
        second = self.commit("second")
        before = self.snapshot()
        notes, problems = self.sync(second, update=True)
        self.assertEqual([], notes)
        self.assertEqual(1, len(problems))
        self.assertIn("gamma", problems[0])
        self.assertEqual(before, self.snapshot())

    def test_update_writes_nothing_without_the_stack_set_file(self):
        self.git("rm", "--quiet", "playbooks/scripts/stack-sets.json")
        self.write(self.src, "kanon/a.md", "# A\n\nNew body.\n")
        second = self.commit("second")
        before = self.snapshot()
        notes, problems = self.sync(second, update=True)
        self.assertEqual([], notes)
        self.assertIn("stack-sets.json", problems[0])
        self.assertEqual(before, self.snapshot())

    def test_a_skill_file_that_is_not_a_regular_file_is_a_problem(self):
        os.symlink("SKILL.md", os.path.join(self.src, "kanon/beta/link.md"))
        second = self.commit("second")
        before = self.snapshot()
        _, problems = self.sync(second, update=True)
        self.assertEqual(1, len(problems))
        self.assertIn("kanon/beta/link.md", problems[0])
        self.assertEqual(before, self.snapshot())

    def test_source_problems_finds_a_file_list_that_differs_from_the_set(self):
        doc = self.doc()
        del doc["skills"]["files"]["beta/SKILL.md"]
        doc["skills"]["files"]["beta/gone.md"] = "0" * 64
        with open(os.path.join(self.skills, "alpha/SKILL.md"), "ab") as f:
            f.write(b"edit\n")
        problems = sync_rules.source_problems(self.src, self.rules, doc, self.skills)
        self.assertIn(".claude/skills/beta/SKILL.md: in the skill set at " + self.first[:12] + " but not in the manifest",
                      problems)
        self.assertIn(".claude/skills/beta/gone.md: in the manifest but not in the skill set at " + self.first[:12],
                      problems)
        self.assertIn(".claude/skills/alpha/SKILL.md: differs from the source at " + self.first[:12], problems)

    def test_a_manifest_without_skills_works(self):
        doc = self.doc()
        del doc["skills"]
        with open(self.manifest_path, "w", encoding="utf-8") as f:
            json.dump(doc, f)
        shutil.rmtree(self.skills)
        self.assertEqual([], self.check())
        self.assertEqual([], sync_rules.source_problems(self.src, self.rules, self.doc(), self.skills))
        self.assertEqual(([], []), self.restore())
        _, problems = self.sync(self.first, update=True)
        self.assertEqual([], problems)
        self.assertNotIn("skills", self.doc())
        self.assertFalse(os.path.exists(self.skills))

    def test_checkout_without_the_pinned_commit_is_a_clear_failure(self):
        stderr = io.StringIO()
        with mock.patch.object(sync_rules, "load_manifest", return_value={
                "source": {"repository": "owner/source", "commit": "0" * 40}, "rules": []}), \
                contextlib.redirect_stderr(stderr):
            self.assertEqual(1, sync_rules.main(["--skills", self.src]))
        self.assertIn("has the pinned commit " + "0" * 40, stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
