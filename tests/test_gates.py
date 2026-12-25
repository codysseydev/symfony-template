"""Gate run: generate repositories whose namespaces sort before Doctrine, between Framework and
Symfony, and after Tests, then run the whole .factory/recipe.yml (setup, five checks, teardown) on each.

Needs Docker and about a minute per repository, so it only runs when SYMFONY_TEMPLATE_GATES=1:
    SYMFONY_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v

The first repository also gets the classes of tests/kanon-breaches/ after its five checks passed. The `arkitect`
and `phpstan` checks must then fail, and the rule IDs they report per class must be exactly the expected ones."""
import collections, importlib.util, json, os, re, subprocess, sys, tempfile, time, unittest

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "new-repo.py")
BREACHES = os.path.join(REPO, "tests", "kanon-breaches")

spec = importlib.util.spec_from_file_location("new_repo", SCRIPT)
new_repo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_repo)

CASES = [
    ("Aardvark Works", "aardvark-works", "Clients,Packs"),
    ("Session Pack Tracker", "session-pack-tracker", "Clients,Packs,Bookings"),
    ("Zebra Desk", "zebra-desk", "Tickets,Agents"),
]


EXPECTED_ARKITECT = collections.Counter({
    ("NotifyingEntity", "SYM-018"): 1,
    ("AbstractBasedController", "SYM-030"): 1,
    ("EntityManagerController", "SYM-036"): 1,
    ("LookupHeartbeatRepository", "SYM-083"): 1,
})
EXPECTED_PHPSTAN = collections.Counter({
    ("FindHeartbeatHandler", "kanon.SYM059.1"): 2,
    # Response twice (positional, named) and JsonResponse four times: it extends Response and both constructors are listed.
    ("ForbiddenResponseController", "kanon.SYM060.1"): 6,
    ("HeartbeatScanner", "kanon.SYM096.1"): 1,
    ("EagerAssociations", "kanon.SYM098.1"): 1,
    ("EagerAssociations", "kanon.SYM098.2"): 1,
    ("EagerAssociations", "kanon.SYM098.3"): 1,
    ("EagerAssociations", "kanon.SYM098.4"): 1,
    ("PositionalEagerAssociation", "kanon.SYM098.1"): 1,
    ("PositionalEagerAssociation", "kanon.SYM098.2"): 1,
    ("PositionalEagerAssociation", "kanon.SYM098.3"): 1,
    ("PositionalEagerAssociation", "kanon.SYM098.4"): 1,
})


def arkitect_pairs(output):
    """Counts of (class, rule id) over every violation in `phparkitect check --format=json`, whose JSON follows a banner."""
    start = re.search(r'\{\s*"totalViolations"', output).start()
    details = json.loads(output[start:output.rindex("}") + 1])["details"]
    return collections.Counter((fqcn.rsplit("\\", 1)[-1], re.search(r"because (SYM-\d+):", item["error"]).group(1))
                               for fqcn, items in details.items() for item in items)


def phpstan_pairs(output):
    """Counts of (class, error identifier) over every error in `phpstan --error-format=json`, whose JSON follows a banner."""
    files = json.JSONDecoder().raw_decode(output[output.index('{"totals"'):])[0]["files"]
    return collections.Counter((os.path.basename(path)[:-len(".php")], message["identifier"])
                               for path, report in files.items() for message in report["messages"])


def parse_recipe(path):
    """Reads the restricted recipe shape: sections, `- name:` lines and one-line `run:` lines."""
    steps, section, name = [], None, None
    with open(path, encoding="utf-8") as f:
        for line in f.read().splitlines():
            if re.fullmatch(r"(setup|checks|teardown):", line):
                section = line[:-1]
            elif m := re.fullmatch(r"  - name: (.+)", line):
                name = m.group(1)
            elif m := re.fullmatch(r"    run: (.+)", line):
                steps.append((section, name, m.group(1)))
    return steps


@unittest.skipUnless(os.environ.get("SYMFONY_TEMPLATE_GATES") == "1", "set SYMFONY_TEMPLATE_GATES=1 to run the Docker gate run")
class GateRunTest(unittest.TestCase):
    def run_breaches(self, repo, steps, namespace):
        """The five checks passed, which is the clean control. Adds the breach classes and runs `arkitect` and `phpstan` again."""
        new_repo.copy_tree(BREACHES, os.path.join(repo, namespace, "Health", "Breaches"), {"{{PRODUCT_NAMESPACE}}": namespace})
        commands = {step: command for section, step, command in steps if section == "checks"}
        for step in ("arkitect", "phpstan"):
            r = subprocess.run(commands[step], shell=True, cwd=repo, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, f"{step} passed with the breach classes\n{(r.stdout + r.stderr)[-2000:]}")
        # The recipe commands are composer scripts. The JSON runs call the same tools in the same container.
        container = commands["arkitect"][:commands["arkitect"].rindex("composer ")]
        tools = {
            "arkitect": (arkitect_pairs, "vendor/bin/phparkitect check --format=json", EXPECTED_ARKITECT),
            "phpstan": (phpstan_pairs, "vendor/bin/phpstan analyse --memory-limit=2G --no-progress --error-format=json", EXPECTED_PHPSTAN),
        }
        for step, (parse, command, expected) in tools.items():
            r = subprocess.run(container + command, shell=True, cwd=repo, capture_output=True, text=True)
            reported = parse(r.stdout + r.stderr)
            print(f"{step} reported:\n" + "\n".join(f"  {cls} {rule} x{count}" for (cls, rule), count in sorted(reported.items())))
            self.assertEqual(dict(expected), dict(reported), f"{step}: expected pairs on the left, reported on the right")

    def run_case(self, name, slug, modules, breaches=False):
        with tempfile.TemporaryDirectory() as tmp:
            repo = os.path.join(tmp, slug)
            cmd = [sys.executable, SCRIPT, "--name", name, "--slug", slug, "--pitch", "Template self-test.", "--target", repo]
            if modules:
                cmd += ["--modules", modules]
            made = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
            failures, table = [], []
            steps = parse_recipe(os.path.join(repo, ".factory", "recipe.yml"))
            try:
                for section, step, command in steps:
                    if section == "teardown":
                        continue
                    start = time.time()
                    r = subprocess.run(command, shell=True, cwd=repo, capture_output=True, text=True)
                    table.append(f"{slug} {section}/{step}: exit {r.returncode} in {time.time() - start:.1f}s")
                    if r.returncode != 0:
                        failures.append(f"{section}/{step}\n{(r.stdout + r.stderr)[-2000:]}")
                        if section == "setup":
                            break
                if breaches and not failures:
                    self.run_breaches(repo, steps, new_repo.studly(name))
            finally:
                for section, step, command in parse_recipe(os.path.join(repo, ".factory", "recipe.yml")):
                    if section == "teardown":
                        subprocess.run(command, shell=True, cwd=repo, capture_output=True, text=True)
                # vendor/ is owned by the container user on some hosts; remove it through Docker-free chmod
                subprocess.run(["chmod", "-R", "u+w", repo], capture_output=True)
            print("\n".join(table))
            self.assertEqual(failures, [], "\n".join(failures))

    def test_aardvark_works_namespace_sorts_before_doctrine(self):
        self.run_case(*CASES[0], breaches=True)

    def test_session_pack_tracker_namespace_sorts_between_framework_and_symfony(self):
        self.run_case(*CASES[1])

    def test_zebra_desk_namespace_sorts_after_tests(self):
        self.run_case(*CASES[2])


if __name__ == "__main__":
    unittest.main()
