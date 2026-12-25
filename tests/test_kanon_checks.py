"""The two generated Kanon check files in template/ must be current with the commit pinned in the manifest.

The tests run scripts/compile-kanon.py. They need node, and the pinned commit: from the checkout named by
KANON_SKILLS_DIR when it has the commit, otherwise fetched once into template/.cache/codyssey-skills (needs network).
They skip, with the reason, only when node is missing or the fetch fails.
    python3 -m unittest tests.test_kanon_checks -v
    KANON_SKILLS_DIR=/path/to/codyssey-skills python3 -m unittest tests.test_kanon_checks -v"""
import contextlib, importlib.util, io, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TEMPLATE = os.path.join(REPO, "template")
COMPILE = os.path.join(REPO, "scripts", "compile-kanon.py")
FILES = ("kanon-phparkitect.php", "kanon-phpstan.neon")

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


def pinned_checkout():
    """Returns (checkout with the pinned commit, None), or (None, why it is not available)."""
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
            return None, f"cannot fetch the pinned commit {pin[:12]}: {e.stderr.decode('utf-8', 'replace').strip()}"
    return sync_rules.CACHE, None


def check(template, checkout):
    out, err = io.StringIO(), io.StringIO()
    with mock.patch.object(compile_kanon, "TEMPLATE", template), \
            contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = compile_kanon.main(["--check", "--skills", checkout])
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
                code, output = check(tmp, self.checkout)
                self.assertEqual(1, code, output)
                self.assertIn(name, output)
                self.assertEqual(before, {n: read(os.path.join(tmp, n)) for n in FILES})

    def test_3_a_missing_copy_fails_and_is_not_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copy(os.path.join(TEMPLATE, FILES[0]), tmp)
            code, output = check(tmp, self.checkout)
            self.assertEqual(1, code, output)
            self.assertFalse(os.path.exists(os.path.join(tmp, FILES[1])))

    def test_4_a_product_carries_both_files_byte_identical(self):
        with tempfile.TemporaryDirectory() as tmp:
            product = os.path.join(tmp, "sample-product")
            made = test_new_repo.make(product, ["--no-git"])
            self.assertEqual(0, made.returncode, made.stdout + made.stderr)
            for name in FILES:
                self.assertEqual(read(os.path.join(TEMPLATE, name)), read(os.path.join(product, name)), name)


if __name__ == "__main__":
    unittest.main()
