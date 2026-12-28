"""The three generated Kanon check files in template/ must be current with the commit pinned in the manifest.

KanonChecksTest runs scripts/compile-kanon.py. It needs node, and the pinned commit: from the checkout named by
KANON_SKILLS_DIR when it has the commit, otherwise fetched once into template/.cache/codyssey-skills (needs network).
It skips, with the reason, only when node is missing or the source repository cannot be reached. A source
repository that answers but lacks the pinned commit is a failure. The other classes need neither.
    python3 -m unittest tests.test_kanon_checks -v
    KANON_SKILLS_DIR=/path/to/codyssey-skills python3 -m unittest tests.test_kanon_checks -v"""
import contextlib, importlib.util, io, os, re, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE = os.path.join(REPO, "template")
COMPILE = os.path.join(REPO, "scripts", "compile-kanon.py")
FILES = ("kanon-phparkitect.php", "kanon-phpstan.neon", "kanon-phpstan-rules.php")

spec = importlib.util.spec_from_file_location("compile_kanon", COMPILE)
compile_kanon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compile_kanon)
sync_rules = compile_kanon.sync_rules

spec = importlib.util.spec_from_file_location("test_new_repo", os.path.join(REPO, "tests", "test_new_repo.py"))
test_new_repo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_new_repo)


def read(path):
    with open(path, "rb") as f:
        return f.read()


def source_answers():
    try:
        return subprocess.run(["git", "ls-remote", sync_rules.SKILLS_URL, "HEAD"], capture_output=True, timeout=30).returncode == 0
    except subprocess.TimeoutExpired:
        return False


@mock.patch.dict(os.environ, {"GIT_TERMINAL_PROMPT": "0"})
def pinned_checkout():
    """Returns (checkout with the pinned commit, None), or (None, why to skip). Raises when the source repository answers but lacks the commit."""
    if not shutil.which("node"):
        return None, "node is not installed"
    pin = sync_rules.load_manifest()["source"]["commit"]
    given = os.environ.get("KANON_SKILLS_DIR")
    if given and sync_rules.has_commit(given, pin):
        return given, None
    if not sync_rules.has_commit(sync_rules.CACHE, pin):
        try:
            sync_rules.fetch(pin)
        except subprocess.CalledProcessError as e:
            reason = f"cannot fetch the pinned commit {pin[:12]}: {e.stderr.decode('utf-8', 'replace').strip()}"
            if source_answers():
                raise AssertionError(f"{sync_rules.SKILLS_URL} answers, but {reason}")
            return None, reason
    return sync_rules.CACHE, None


def compile_in(template, checkout, *flags):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(compile_kanon, "TEMPLATE", template), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = compile_kanon.main([*flags, "--skills", checkout])
    return code, out.getvalue() + err.getvalue()


class KanonChecksTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.checkout, reason = pinned_checkout()
        if reason:
            raise unittest.SkipTest(reason)

    def test_1_generated_files_are_current(self):
        run = subprocess.run([sys.executable, COMPILE, "--check", "--skills", self.checkout], capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    def test_2_an_edited_copy_fails_and_stays_as_it_is(self):
        for name in FILES:
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                for n in FILES:
                    shutil.copy(os.path.join(TEMPLATE, n), tmp)
                edited = os.path.join(tmp, name)
                with open(edited, "ab") as f:
                    f.write(b"# edited\n")
                before = {n: read(os.path.join(tmp, n)) for n in FILES}
                code, output = compile_in(tmp, self.checkout, "--check")
                self.assertEqual(1, code, output)
                self.assertIn(f"{name} is not current", output)
                self.assertEqual(before, {n: read(os.path.join(tmp, n)) for n in FILES})

    def test_3_a_missing_copy_fails_and_is_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(TEMPLATE, FILES[0]), tmp)
            code, output = compile_in(tmp, self.checkout, "--check")
            self.assertEqual(1, code, output)
            self.assertIn(f"{FILES[1]} does not exist", output)
            self.assertFalse(os.path.exists(os.path.join(tmp, FILES[1])))

    def test_4_without_check_an_edited_copy_is_written_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in FILES:
                shutil.copy(os.path.join(TEMPLATE, name), tmp)
            with open(os.path.join(tmp, FILES[0]), "ab") as f:
                f.write(b"// edited\n")
            code, output = compile_in(tmp, self.checkout)
            self.assertEqual(0, code, output)
            for name in FILES:
                self.assertEqual(read(os.path.join(TEMPLATE, name)), read(os.path.join(tmp, name)), name)


class KanonProductTest(unittest.TestCase):
    """Needs neither node nor the pinned commit."""

    def test_1_a_product_carries_the_three_files_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            product = os.path.join(tmp, "sample-product")
            made = test_new_repo.make(product, ["--no-git"])
            self.assertEqual(0, made.returncode, made.stdout + made.stderr)
            for name in FILES:
                self.assertEqual(read(os.path.join(TEMPLATE, name)), read(os.path.join(product, name)), name)


class RuleCountTest(unittest.TestCase):
    """The texts that name how many rules are generated must match the rules compiled. Needs no Node."""

    def test_the_counts_in_the_texts_are_the_compiled_rules(self):
        spec = importlib.util.spec_from_file_location("compile_kanon", os.path.join(REPO, "scripts", "compile-kanon.py"))
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        compiled = sum(len(ids) for _, ids, _ in module.TARGETS)
        for path, pattern in (("template/CLAUDE.md", r"hold (\d+) generated Kanon rules"),
                              ("README.md", r"`kanon-phpstan-rules\.php`: (\d+) Kanon rules")):
            with self.subTest(path=path):
                found = re.search(pattern, read(os.path.join(REPO, path)).decode("utf-8"))
                self.assertIsNotNone(found, f"{path} does not name the number of rules")
                self.assertEqual(compiled, int(found.group(1)))


class StubTestCase(unittest.TestCase):
    """Has no tests. Stubs stand in for the commands on PATH, so no node, pin or network is needed."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp, self.bin = tmp.name, os.path.join(tmp.name, "bin")
        os.mkdir(self.bin)

    def stub(self, name, body):
        path = os.path.join(self.bin, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(f"#!/bin/sh\n{body}\n")
        os.chmod(path, 0o755)

    def stubs(self, node="echo unsupported >&2; exit 2"):
        self.stub("node", node)
        self.stub("git", f'exec "{shutil.which("git")}" "$@"')

    def source(self, *files):
        """A git repository with one commit that holds `files`. Returns (path, commit)."""
        repo = os.path.join(self.tmp, "source")
        for name in files:
            sync_rules.write_bytes(os.path.join(repo, name), b"")
        subprocess.run(["git", "init", "--quiet", repo], check=True)
        sync_rules.git("add", "--all", cwd=repo)
        sync_rules.git("-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false",
                       "commit", "--quiet", "--allow-empty", "--message", "Source", cwd=repo)
        return repo, sync_rules.git("rev-parse", "HEAD", cwd=repo).decode().strip()


class KanonCannotRunTest(StubTestCase):
    """Exit code 2 for every reason the check cannot run."""

    def assert_cannot_run(self, expected, *args, pin="0" * 40):
        """Runs --check with only the stubs on PATH. Expects exit 2 and one line on stderr that has `expected`."""
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"PATH": self.bin}), \
                mock.patch.object(sync_rules, "load_manifest", lambda: {"source": {"commit": pin}}), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            os.environ.pop("KANON_SKILLS_DIR", None)
            code = compile_kanon.main(["--check", *args])
        self.assertEqual(2, code, out.getvalue() + err.getvalue())
        self.assertIn(expected, err.getvalue())
        self.assertEqual(1, len(err.getvalue().splitlines()), err.getvalue())

    def test_1_node_missing(self):
        self.assert_cannot_run("node is not installed")

    def test_2_git_missing(self):
        self.stub("node", "exit 2")
        self.assert_cannot_run("git is not installed")

    def test_3_checkout_lacks_the_pinned_commit(self):
        self.stubs()
        self.assert_cannot_run("is not a git checkout that has the pinned commit", "--skills", self.source()[0])

    def test_4_pinned_commit_cannot_be_fetched(self):
        self.stubs()
        with mock.patch.object(sync_rules, "CACHE", os.path.join(self.tmp, "cache")), \
                mock.patch.object(sync_rules, "SKILLS_URL", os.path.join(self.tmp, "nowhere")):
            self.assert_cannot_run("Cannot fetch the pinned commit")

    def test_5_git_archive_fails(self):
        self.stubs()
        repo, pin = self.source("other.txt")
        self.assert_cannot_run("Cannot read the kanon folder", "--skills", repo, pin=pin)

    def test_6_compiler_cannot_run(self):
        self.stubs()
        repo, pin = self.source("kanon/other.txt")
        self.assert_cannot_run("The Kanon compiler gave no result (exit 2): unsupported. "
                               "It needs Node 22.18 or newer on the 22 line, or 24.2 or newer.", "--skills", repo, pin=pin)

    def test_7_compiler_crashes(self):
        self.stubs("printf '%s\\n' 'node:internal/modules:1' '  throw err;' '' 'Error: Cannot find module' '    at load (node:1:2)' >&2; exit 1")
        repo, pin = self.source("kanon/other.txt")
        self.assert_cannot_run("The Kanon compiler gave no result (exit 1): Error: Cannot find module. It needs", "--skills", repo, pin=pin)

    def test_8_compiler_prints_nothing(self):
        self.stubs("exit 0")
        repo, pin = self.source("kanon/other.txt")
        self.assert_cannot_run("The Kanon compiler gave no result (exit 0): nothing on stderr. It needs", "--skills", repo, pin=pin)

    def test_9_unexpected_error(self):
        self.stubs()
        sync_rules.write_bytes(os.path.join(self.tmp, "file"), b"")
        with mock.patch.object(sync_rules, "CACHE", os.path.join(self.tmp, "file", "cache")):
            self.assert_cannot_run("NotADirectoryError: ")


class PinnedCheckoutTest(StubTestCase):
    """When KanonChecksTest skips and when it fails."""

    def pinned_checkout(self, url):
        with mock.patch.dict(os.environ, {"PATH": self.bin}), \
                mock.patch.object(sync_rules, "load_manifest", lambda: {"source": {"commit": "1" * 40}}), \
                mock.patch.object(sync_rules, "CACHE", os.path.join(self.tmp, "cache")), \
                mock.patch.object(sync_rules, "SKILLS_URL", url):
            os.environ.pop("KANON_SKILLS_DIR", None)
            os.environ.pop("GIT_TERMINAL_PROMPT", None)
            return pinned_checkout()

    def test_1_source_without_the_pinned_commit_fails(self):
        self.stubs()
        repo = self.source()[0]
        with self.assertRaisesRegex(AssertionError, "answers, but cannot fetch the pinned commit"):
            self.pinned_checkout(repo)

    def test_2_unreachable_source_skips(self):
        self.stubs()
        checkout, reason = self.pinned_checkout(os.path.join(self.tmp, "nowhere"))
        self.assertIsNone(checkout)
        self.assertIn("cannot fetch the pinned commit", reason)

    def test_3_probe_that_times_out_skips(self):
        self.stubs()
        repo, run = self.source()[0], subprocess.run

        def timed_out(cmd, **options):
            if "ls-remote" in cmd and options.get("timeout"):
                raise subprocess.TimeoutExpired(cmd, options["timeout"])
            return run(cmd, **options)

        with mock.patch.object(subprocess, "run", timed_out):
            checkout, reason = self.pinned_checkout(repo)
        self.assertIsNone(checkout)
        self.assertIn("cannot fetch the pinned commit", reason)

    def test_4_git_never_asks_for_a_username(self):
        log = os.path.join(self.tmp, "log")
        self.stub("node", "exit 2")
        self.stub("git", f'echo "$1 $GIT_TERMINAL_PROMPT" >> "{log}"; [ "$1" = init ]')
        self.pinned_checkout("unused")
        calls = read(log).decode().splitlines()
        self.assertIn("fetch 0", calls)
        self.assertIn("ls-remote 0", calls)


class RouteNamesTest(unittest.TestCase):
    """SYM-034 wants {module}.{resource}.{action}. The names that the template and its skills show must pass it,
    or a product that copies an example breaks the gate. Needs no Node."""

    NAME = re.compile(r"""#\[Route\([^\n]*?name:\s*['"]([^'"]+)['"]""")

    def names(self):
        found = []
        for folder in ("template", "module-template"):
            for root, dirs, files in os.walk(os.path.join(REPO, folder)):
                dirs[:] = [d for d in dirs if d not in ("vendor", ".cache", "var", "node_modules")]
                for name in files:
                    if name.endswith((".php", ".md")) and not name.startswith("kanon-"):
                        with open(os.path.join(root, name), encoding="utf-8") as f:
                            found += [(os.path.join(root, name), n) for n in self.NAME.findall(f.read())]
        return found

    def test_every_route_name_shown_has_three_segments(self):
        names = self.names()
        self.assertTrue(any(path.endswith("new-slice/SKILL.md") for path, _ in names), "the new-slice example was not found")
        self.assertTrue(any(path.endswith("GetStatusController.php") for path, _ in names))
        for path, name in names:
            with self.subTest(path=os.path.relpath(path, REPO), name=name):
                self.assertRegex(name, r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")


if __name__ == "__main__":
    unittest.main()
