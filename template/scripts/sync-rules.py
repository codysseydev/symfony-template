#!/usr/bin/env python3
"""Keep .ai/rules/ and the Kanon skill folders in .claude/skills/ in line with one pinned commit of the public Kanon source repository.

Each rule copy is a `paths:` frontmatter block, a blank line, then the bytes of its source file.
scripts/rules-manifest.json records the pinned commit (source.commit) and, for every copy, its
file name, its source path, its globs and the sha256 of the source file. Sources are read from
git objects at the pinned commit, so the working tree of a checkout never leaks in. The script
finds its repository root as its own scripts/.., so it works the same at the template root (run
it as template/scripts/sync-rules.py) and in a generated product (scripts/sync-rules.py).

The skills come from the same pin. `skills.stack` in the manifest names a stack in
playbooks/scripts/stack-sets.json at that commit. Its skill folders (those of a stack it extends, then its
own skills, then its siblings) are copied from kanon/<name>/ to .claude/skills/<name>/, byte for byte, without
the files the stack-set file excludes. The set is never listed by hand. `skills.files` is a lock written only
by --update: each file's path under .claude/skills/ and its sha256, so an offline --check can name a drifted
file. A manifest without `skills` syncs rules only.

    python3 scripts/sync-rules.py                   restore the copies from the pinned commit
    python3 scripts/sync-rules.py --check           offline: copies match the manifest, no stray files
    python3 scripts/sync-rules.py --update          move the pin to the newest main, rewrite copies and manifest
    python3 scripts/sync-rules.py --update --ref <rev>   move the pin to <rev> (over the network: a full sha or a branch)

To add a rule copy, add its file, source and paths to the manifest, run --update and add a row
to .ai/rules/index.md.

Files named local-*.md in .ai/rules/ belong to the product: --check ignores them and a sync
never touches them. So do the skill folders in .claude/skills/ that the manifest does not list. A
file inside a listed skill folder that the manifest does not list is a stray. --update deletes a
file that left the set only when its bytes still match the old lock; an edited one stays and is reported.

Source of the references, first match wins:
    --skills <dir>, then the KANON_SKILLS_DIR environment variable (both: a git checkout of the
    Kanon source repository), then a shallow fetch into .cache/codyssey-skills (needs network).
With a checkout, --check also compares every copy and skill file with its source at the pinned commit."""
import argparse, hashlib, json, os, subprocess, sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
MANIFEST = os.path.join(REPO, "scripts", "rules-manifest.json")
RULES = os.path.join(REPO, ".ai", "rules")
SKILLS = os.path.join(REPO, ".claude", "skills")
SKILLS_ROOT = ".claude/skills/"
SETS_PATH = "playbooks/scripts/stack-sets.json"
CACHE = os.path.join(REPO, ".cache/codyssey-skills")
SKILLS_URL = "https://github.com/codysseydev/codyssey-skills"


def render(paths, body):
    head = "---\npaths:\n" + "".join(f'  - "{p}"\n' for p in paths) + "---\n\n"
    return head.encode("utf-8") + body


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def git(*args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True).stdout


def has_commit(repo, commit):
    return os.path.isdir(repo) and subprocess.run(
        ["git", "cat-file", "-e", commit + "^{commit}"], cwd=repo, capture_output=True).returncode == 0


def load_manifest(path=MANIFEST):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def write_bytes(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def strays(rules_dir, rules):
    known = {r["file"] for r in rules} | {"index.md"}
    names = sorted(os.listdir(rules_dir)) if os.path.isdir(rules_dir) else []
    return [f"{n}: in .ai/rules/ but not in the manifest" for n in names
            if n not in known and not (n.startswith("local-") and n.endswith(".md"))]


def check(rules_dir=RULES, manifest=None, skills_dir=SKILLS):
    """Offline, no git. Returns the problems: a copy or skill file that is missing or differs from the manifest, a stray file."""
    doc = load_manifest() if manifest is None else manifest
    rules = doc["rules"]
    problems = []
    for rule in rules:
        target = os.path.join(rules_dir, rule["file"])
        if not os.path.isfile(target):
            problems.append(f"{rule['file']}: missing")
            continue
        data, head = read_bytes(target), render(rule["paths"], b"")
        if not data.startswith(head):
            problems.append(f"{rule['file']}: paths header differs from the manifest paths")
        elif sha256(data[len(head):]) != rule.get("sha256"):
            problems.append(f"{rule['file']}: body differs from the manifest sha256")
    locked = doc.get("skills", {}).get("files", {})
    for path, digest in locked.items():
        target = os.path.join(skills_dir, path)
        if not os.path.isfile(target):
            problems.append(f"{SKILLS_ROOT}{path}: missing")
        elif sha256(read_bytes(target)) != digest:
            problems.append(f"{SKILLS_ROOT}{path}: body differs from the manifest sha256")
    return problems + strays(rules_dir, rules) + skill_strays(skills_dir, locked)


def source_problems(repo, rules_dir=RULES, manifest=None, skills_dir=SKILLS):
    """Compares every copy and skill file with its source at the pinned commit. `repo` is a git checkout that has the commit."""
    doc = load_manifest() if manifest is None else manifest
    commit = doc["source"]["commit"]
    problems = []
    for rule in doc["rules"]:
        try:
            body = git("show", f"{commit}:{rule['source']}", cwd=repo)
        except subprocess.CalledProcessError:
            problems.append(f"{rule['file']}: source {rule['source']} not found at {commit[:12]}")
            continue
        target = os.path.join(rules_dir, rule["file"])
        if os.path.isfile(target) and read_bytes(target) != render(rule["paths"], body):
            problems.append(f"{rule['file']}: differs from {rule['source']} at {commit[:12]}")
    if "skills" in doc:
        files, found = resolve_skills(repo, commit, doc["skills"]["stack"])
        problems += found + skill_problems(doc["skills"]["files"], files, commit)
        for path, body in sorted(files.items()):
            target = os.path.join(skills_dir, path)
            if os.path.isfile(target) and read_bytes(target) != body:
                problems.append(f"{SKILLS_ROOT}{path}: differs from the source at {commit[:12]}")
    return problems


def skill_folders(stacks, name):
    """The folders of a stack: those of the stack it extends, then its skills, then its siblings, each once."""
    if name not in stacks:
        raise KeyError(name)
    stack = stacks[name]
    folders = skill_folders(stacks, stack["extends"]) if stack.get("extends") else []
    return list(dict.fromkeys(folders + stack.get("skills", []) + stack.get("siblings", [])))


def excluded(rel, exclude):
    return any(seg in exclude.get("dirs", []) for seg in rel.split("/")[:-1]) or \
        any(rel.endswith(suffix) for suffix in exclude.get("suffixes", []))


def resolve_skills(repo, commit, stack):
    """Returns ({"<skill>/<path>": bytes}, problems) for the stack's skill set at `commit`."""
    try:
        sets = json.loads(git("show", f"{commit}:{SETS_PATH}", cwd=repo))
    except subprocess.CalledProcessError:
        return {}, [f"{SETS_PATH} not found at {commit[:12]}"]
    try:
        folders = skill_folders(sets["stacks"], stack)
    except KeyError:
        return {}, [f"stack {stack} is not in {SETS_PATH} at {commit[:12]}"]
    files, problems = {}, []
    for name in folders:
        listing = git("ls-tree", "-r", "-z", commit, "--", f"kanon/{name}/", cwd=repo).decode("utf-8")
        found = 0
        for record in filter(None, listing.split("\0")):
            info, src = record.split("\t", 1)
            mode, kind, _ = info.split()
            rel = src[len(f"kanon/{name}/"):]
            if excluded(rel, sets.get("exclude", {})):
                continue
            if kind != "blob" or mode not in ("100644", "100755"):
                problems.append(f"{src}: a {kind} with mode {mode}, only regular files are copied")
                continue
            files[f"{name}/{rel}"] = git("show", f"{commit}:{src}", cwd=repo)
            found += 1
        if not found:
            problems.append(f"kanon/{name}/: no files left at {commit[:12]} after the exclusions")
    return files, problems


def skill_problems(locked, files, commit):
    """Compares the manifest's file list with the resolved set. Returns the problems."""
    problems = [f"{SKILLS_ROOT}{p}: in the skill set at {commit[:12]} but not in the manifest"
                for p in sorted(files) if p not in locked]
    return problems + [f"{SKILLS_ROOT}{p}: in the manifest but not in the skill set at {commit[:12]}"
                       for p in sorted(locked) if p not in files]


def skill_strays(skills_dir, locked, ignore=()):
    found = []
    for folder in sorted({p.split("/")[0] for p in locked}):
        for base, _, names in os.walk(os.path.join(skills_dir, folder)):
            for n in names:
                rel = os.path.relpath(os.path.join(base, n), skills_dir).replace(os.sep, "/")
                if rel not in locked and rel not in ignore:
                    found.append(rel)
    return [f"{SKILLS_ROOT}{p}: in a managed skill folder but not in the manifest" for p in sorted(found)]


def prune(skills_dir, path):
    folder = os.path.dirname(os.path.join(skills_dir, path))
    while folder != skills_dir and not os.listdir(folder):
        os.rmdir(folder)
        folder = os.path.dirname(folder)


def sync(repo, commit, rules_dir=RULES, manifest_path=MANIFEST, update=False, skills_dir=SKILLS):
    """Writes the copies and skill files from `commit` of the source checkout. Returns (notes, problems).
    Without `update` the manifest is only read, and a source must hash as it records.
    With `update` the pin and hashes are rewritten, and nothing is written when a source is missing
    or the skill set cannot be resolved."""
    doc = load_manifest(manifest_path)
    notes, problems, bodies = [], [], {}
    for rule in doc["rules"]:
        try:
            body = git("show", f"{commit}:{rule['source']}", cwd=repo)
        except subprocess.CalledProcessError:
            problems.append(f"{rule['file']}: source {rule['source']} not found at {commit[:12]}")
            continue
        if not update and sha256(body) != rule.get("sha256"):
            problems.append(f"{rule['file']}: {rule['source']} at {commit[:12]} does not match the manifest sha256")
            continue
        bodies[rule["file"]] = body
    skills = doc.get("skills")
    locked = dict(skills["files"]) if skills else {}
    files = {}
    if skills:
        files, found = resolve_skills(repo, commit, skills["stack"])
        problems += found
        if not update:
            problems += skill_problems(locked, files, commit)
    if update and problems:
        return notes, problems
    for rule in doc["rules"]:
        if rule["file"] not in bodies:
            continue
        target = os.path.join(rules_dir, rule["file"])
        want = render(rule["paths"], bodies[rule["file"]])
        if not os.path.isfile(target) or read_bytes(target) != want:
            write_bytes(target, want)
            notes.append("updated " + rule["file"])
        rule["sha256"] = sha256(bodies[rule["file"]])
    left = []
    for path, body in sorted(files.items()):
        if not update and path in locked and sha256(body) != locked[path]:
            problems.append(f"{SKILLS_ROOT}{path}: source at {commit[:12]} does not match the manifest sha256")
            continue
        if not update and path not in locked:
            continue
        target = os.path.join(skills_dir, path)
        if not os.path.isfile(target) or read_bytes(target) != body:
            write_bytes(target, body)
            notes.append(f"updated {SKILLS_ROOT}{path}")
    if update:
        for path in sorted(set(locked) - set(files)):
            target = os.path.join(skills_dir, path)
            if not os.path.isfile(target):
                continue
            if sha256(read_bytes(target)) == locked[path]:
                os.remove(target)
                prune(skills_dir, path)
                notes.append(f"removed {SKILLS_ROOT}{path}")
            else:
                left.append(path)
                problems.append(f"{SKILLS_ROOT}{path}: left the skill set but was edited, left in place")
        if skills:
            skills["files"] = {p: sha256(files[p]) for p in sorted(files)}
        doc["source"]["commit"] = commit
        text = (json.dumps(doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
        if read_bytes(manifest_path) != text:
            write_bytes(manifest_path, text)
            notes.append(f"manifest pinned at {commit}")
    return notes, problems + strays(rules_dir, doc["rules"]) + skill_strays(skills_dir, doc.get("skills", {}).get("files", {}), left)


def fetch(ref):
    """Shallow-fetches `ref` from the public source repository into the cache. Returns the commit sha."""
    if not os.path.isdir(os.path.join(CACHE, ".git")):
        os.makedirs(CACHE, exist_ok=True)
        git("init", "--quiet", cwd=CACHE)
    git("fetch", "--quiet", "--depth", "1", SKILLS_URL, ref, cwd=CACHE)
    return git("rev-parse", "FETCH_HEAD^{commit}", cwd=CACHE).decode().strip()


def fail(message):
    print(message, file=sys.stderr)
    return 1


def run(args):
    doc = load_manifest()
    pin = doc["source"]["commit"]
    given = args.skills or os.environ.get("KANON_SKILLS_DIR")
    repo = os.path.abspath(given) if given else CACHE
    if given and not args.update and not has_commit(repo, pin):
        return fail(f"{repo} is not a git checkout that has the pinned commit {pin}. "
                    "Fetch it there, or run without --skills and KANON_SKILLS_DIR.")
    if args.check:
        problems = check(manifest=doc)
        if given:
            problems += source_problems(repo, manifest=doc)
        if problems:
            return fail("\n".join(["Rule copies drifted. Run: python3 scripts/sync-rules.py", *problems]))
        print(f"{len(doc['rules'])} rule copies and {len(doc.get('skills', {}).get('files', {}))} skill files match "
              f"{doc['source']['repository']} at {pin[:12]}.")
        return 0
    if args.update:
        if not given:
            commit = fetch(args.ref or "main")
        elif os.path.isdir(repo):
            commit = git("rev-parse", "--verify", (args.ref or "HEAD") + "^{commit}", cwd=repo).decode().strip()
        else:
            return fail(f"{repo} is not a git checkout.")
    else:
        commit = pin
        if not given and not (os.path.isdir(os.path.join(CACHE, ".git")) and has_commit(CACHE, pin)):
            fetch(pin)
    notes, problems = sync(repo, commit, update=args.update)
    for note in notes:
        print(note)
    if problems:
        return fail("\n".join("WARNING " + p for p in problems))
    doc = load_manifest()
    print(f"{len(doc['rules'])} rule copies and {len(doc.get('skills', {}).get('files', {}))} skill files in line with "
          f"{doc['source']['repository']} at {commit[:12]}.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="write nothing, exit 1 when a copy drifted")
    mode.add_argument("--update", action="store_true", help="move the pin, rewrite copies, skill files and manifest")
    ap.add_argument("--ref", help="with --update: the revision to pin; default main, or HEAD of the checkout")
    ap.add_argument("--skills", help="path to a git checkout of the Kanon source repository")
    args = ap.parse_args(argv)
    if args.ref and not args.update:
        ap.error("--ref needs --update")
    try:
        return run(args)
    except subprocess.CalledProcessError as e:
        return fail(f"git {' '.join(e.cmd[1:])} failed: {e.stderr.decode('utf-8', 'replace').strip()}")


if __name__ == "__main__":
    sys.exit(main())
