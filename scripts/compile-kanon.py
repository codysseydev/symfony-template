#!/usr/bin/env python3
"""Generate the two Kanon check files of the template from the commit pinned in template/scripts/rules-manifest.json.

    python3 scripts/compile-kanon.py            write template/kanon-phparkitect.php and template/kanon-phpstan.neon
    python3 scripts/compile-kanon.py --check    write nothing, exit 1 when either file is missing or differs

The rule IDs, the stack and the two file names live here and nowhere else. The compiler is
kanon/kanon-compile/scripts/compile.mjs of the Kanon source repository. It runs from a copy of the `kanon`
folder taken with `git archive` at the pinned commit, so the working tree of a checkout never leaks in.
Needs node (22.18 or newer) and the pinned commit.

Source of the commit, first match wins:
    --skills <dir>, then the KANON_SKILLS_DIR environment variable (both: a git checkout of the
    Kanon source repository), then a shallow fetch into template/.cache/codyssey-skills (needs network).

The products do not run this script: they carry the two generated files and need neither node nor a checkout."""
import argparse, importlib.util, io, json, os, shutil, subprocess, sys, tarfile, tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TEMPLATE = os.path.join(REPO, "template")
COMPILE = os.path.join("kanon", "kanon-compile", "scripts", "compile.mjs")
STACK = "symfony"
TARGETS = [
    ("phparkitect", ["SYM-018", "SYM-030", "SYM-036", "SYM-083"], "kanon-phparkitect.php"),
    ("phpstan", ["SYM-059", "SYM-060", "SYM-096", "SYM-098"], "kanon-phpstan.neon"),
]

spec = importlib.util.spec_from_file_location("sync_rules", os.path.join(TEMPLATE, "scripts", "sync-rules.py"))
sync_rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_rules)


def fail(message):
    print(message, file=sys.stderr)
    return 1


def source_repo(given, pin):
    """Returns (git checkout that has the pin, None) or (None, the error message)."""
    if given:
        repo = os.path.abspath(given)
        if not sync_rules.has_commit(repo, pin):
            return None, (f"{repo} is not a git checkout that has the pinned commit {pin}. "
                          "Fetch it there, or run without --skills and KANON_SKILLS_DIR.")
        return repo, None
    if not sync_rules.has_commit(sync_rules.CACHE, pin):
        try:
            sync_rules.fetch(pin)
        except subprocess.CalledProcessError as e:
            return None, (f"Cannot fetch the pinned commit {pin} (needs network): "
                          f"{e.stderr.decode('utf-8', 'replace').strip()}\nGive a checkout with --skills <dir>.")
    return sync_rules.CACHE, None


def export_kanon(repo, pin, dest):
    archive = sync_rules.git("archive", pin, "kanon", cwd=repo)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, filter="data")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write nothing, exit 1 when a generated file is not current")
    ap.add_argument("--skills", help="path to a git checkout of the Kanon source repository")
    args = ap.parse_args(argv)
    if not shutil.which("node"):
        return fail("node is not installed. The Kanon compiler needs node 22.18 or newer.")
    pin = sync_rules.load_manifest()["source"]["commit"]
    repo, error = source_repo(args.skills or os.environ.get("KANON_SKILLS_DIR"), pin)
    if error:
        return fail(error)
    status = 0
    with tempfile.TemporaryDirectory() as tmp:
        export_kanon(repo, pin, tmp)
        params = os.path.join(tmp, "params.json")
        with open(params, "w", encoding="utf-8") as f:
            json.dump({}, f)
        for tool, ids, name in TARGETS:
            cmd = ["node", os.path.join(tmp, COMPILE), tool, "--stack", STACK, "--params", params,
                   "--only", ",".join(ids), "--out", os.path.join(TEMPLATE, name)]
            if args.check:
                cmd.append("--check")
            run = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
            print(run.stdout, end="")
            print(run.stderr, end="", file=sys.stderr)
            status |= run.returncode
    return 1 if status else 0


if __name__ == "__main__":
    sys.exit(main())
