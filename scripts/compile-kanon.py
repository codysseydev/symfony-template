#!/usr/bin/env python3
"""Generate the three Kanon check files of the template from the commit pinned in template/scripts/rules-manifest.json.

    python3 scripts/compile-kanon.py            write template/kanon-phparkitect.php, template/kanon-phpstan.neon
                                                and template/kanon-phpstan-rules.php
    python3 scripts/compile-kanon.py --check    write nothing, exit 1 when a file is missing or differs

Exit codes:
    0    the three files are current, or were written
    1    a file is missing or differs, or the compiler reports a problem, such as a rule that does not compile
    2    the check could not run: node or git is missing, the pinned commit or its `kanon` folder cannot be
         read, the compiler ends without a result, or any unexpected error

TARGETS below decides which rule IDs go into which file. template/phparkitect.php and template/phpstan.neon
include the files by name, and tests/test_gates.py expects the same rule IDs. The compiler is
kanon/kanon-compile/scripts/compile.mjs of the Kanon source repository. It runs from a copy of the `kanon`
folder taken with `git archive` at the pinned commit, so the working tree of a checkout never leaks in.
Needs git, the pinned commit and Node 22.18 or newer on the 22 line, or 24.2 or newer (not 23, 24.0 or 24.1).

Source of the commit, first match wins:
    --skills <dir>, then the KANON_SKILLS_DIR environment variable (both: a git checkout of the
    Kanon source repository), then a shallow fetch into template/.cache/codyssey-skills (needs network).

The products do not run this script: they carry the three generated files and need neither node nor a checkout."""
import argparse, importlib.util, io, json, os, re, shutil, subprocess, sys, tarfile, tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
TEMPLATE = os.path.join(REPO, "template")
COMPILE = os.path.join("kanon", "kanon-compile", "scripts", "compile.mjs")
STACK = "symfony"
NODE = "Node 22.18 or newer on the 22 line, or 24.2 or newer"
TARGETS = [
    ("phparkitect", ["SYM-011", "SYM-018", "SYM-020", "SYM-030", "SYM-036", "SYM-064", "SYM-083", "SYM-089"],
     "kanon-phparkitect.php"),
    ("phpstan", ["PHP-002", "SYM-004", "SYM-016", "SYM-017", "SYM-023", "SYM-034", "SYM-039", "SYM-059", "SYM-060",
                 "SYM-078", "SYM-080", "SYM-096", "SYM-098"], "kanon-phpstan.neon"),
]
# Values for the parameters of those rules (kanon/kanon-compile/phparkitect.json, "params"). The template names its
# domain events *Event (ClassShapeRules), so SYM-023 reads that pattern.
PARAMS = {"event_class_names": ["*Event"]}

spec = importlib.util.spec_from_file_location("sync_rules", os.path.join(TEMPLATE, "scripts", "sync-rules.py"))
sync_rules = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync_rules)


def cannot_run(message):
    print(message, file=sys.stderr)
    return 2


def one_line(stderr):
    return " ".join(stderr.split())


def compiler_reason(stderr):
    """The error line of a Node crash without its stack trace, otherwise the first line."""
    found = re.search(r"^\w*Error\b.*", stderr, re.M) or re.search(r"\S.*", stderr)
    return one_line(found.group()).rstrip(".") if found else "nothing on stderr"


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
                          f"{one_line(e.stderr.decode('utf-8', 'replace'))} Give a checkout with --skills <dir>.")
    return sync_rules.CACHE, None


def export_kanon(repo, pin, dest):
    archive = sync_rules.git("archive", pin, "kanon", cwd=repo)
    # Older Pythons, such as the 3.9.6 of macOS, have no extraction filters.
    options = {"filter": "data"} if hasattr(tarfile, "data_filter") else {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(dest, **options)


def compile_files(args):
    if not shutil.which("node"):
        return cannot_run(f"node is not installed. The Kanon compiler needs {NODE}.")
    if not shutil.which("git"):
        return cannot_run("git is not installed. The Kanon compiler is read from the pinned commit with git.")
    pin = sync_rules.load_manifest()["source"]["commit"]
    repo, error = source_repo(args.skills or os.environ.get("KANON_SKILLS_DIR"), pin)
    if error:
        return cannot_run(error)
    status = 0
    with tempfile.TemporaryDirectory() as tmp:
        try:
            export_kanon(repo, pin, tmp)
        except subprocess.CalledProcessError as e:
            return cannot_run(f"Cannot read the kanon folder of {pin} in {repo}, which must be the root of the checkout: "
                              f"{one_line(e.stderr.decode('utf-8', 'replace'))}")
        params = os.path.join(tmp, "params.json")
        with open(params, "w", encoding="utf-8") as f:
            json.dump(PARAMS, f)
        for tool, ids, name in TARGETS:
            cmd = ["node", os.path.join(tmp, COMPILE), tool, "--stack", STACK, "--params", params,
                   "--only", ",".join(ids), "--out", os.path.join(TEMPLATE, name)]
            if args.check:
                cmd.append("--check")
            run = subprocess.run(cmd, cwd=tmp, capture_output=True, text=True)
            if run.returncode not in (0, 1) or not run.stdout.strip():
                return cannot_run(f"The Kanon compiler gave no result (exit {run.returncode}): {compiler_reason(run.stderr)}. "
                                  f"It needs {NODE}.")
            print(run.stdout, end="")
            print(run.stderr, end="", file=sys.stderr)
            status |= run.returncode
    return status


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="write nothing, exit 1 when a generated file is not current")
    ap.add_argument("--skills", help="path to a git checkout of the Kanon source repository")
    args = ap.parse_args(argv)
    try:
        return compile_files(args)
    except Exception as e:
        return cannot_run(f"{type(e).__name__}: {one_line(str(e))}")


if __name__ == "__main__":
    sys.exit(main())
