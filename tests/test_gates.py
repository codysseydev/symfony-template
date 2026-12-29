"""Gate run: generate repositories whose namespaces sort before Doctrine, between Framework and
Symfony, and after Tests, then run the whole .factory/recipe.yml (setup, five checks, teardown) on each.

Needs Docker and about a minute per repository, so it only runs when SYMFONY_TEMPLATE_GATES=1:
    SYMFONY_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v
Without it only GateReportTest runs, which needs no Docker.

After its five checks passed, the first repository gets the class of tests/wiring-fault/, and `phpstan` must fail on
`lint:container`. Then that class goes and the classes of tests/kanon-breaches/ come in. The `arkitect`
and `phpstan` checks must then fail, and the rule IDs they report per class must be exactly the expected ones.
The classes in tests/kanon-breaches/Correct/ come close to a rule and are correct, so they have no expected finding."""
import collections, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, time, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "new-repo.py")
BREACHES = os.path.join(REPO, "tests", "kanon-breaches")
WIRING_FAULT = os.path.join(REPO, "tests", "wiring-fault")

spec = importlib.util.spec_from_file_location("new_repo", SCRIPT)
new_repo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_repo)

spec = importlib.util.spec_from_file_location("compile_kanon", os.path.join(REPO, "scripts", "compile-kanon.py"))
compile_kanon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compile_kanon)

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
    ("OrderSummaryDto", "SYM-011"): 1,
    # The constructor parameter and the return type of mailer().
    ("MailingService", "SYM-020"): 2,
    ("EntityManagerEntity", "SYM-064"): 1,
    ("ParameterBagReader", "SYM-089"): 1,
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
    ("ExchangeRates", "kanon.PHP002.1"): 1,
    ("ReportQueryHandler", "kanon.SYM016.1"): 1,
    ("ReportQueryHandler", "kanon.SYM017.1"): 1,
    ("CountCommandHandler", "kanon.SYM017.2"): 1,
    ("OrderPlacedEvent", "kanon.SYM023.1"): 1,
    ("UnnamedRouteController", "kanon.SYM034.1"): 1,
    ("UnnamedRouteController", "kanon.SYM034.2"): 1,
    ("ValidatingController", "kanon.SYM039.1"): 1,
    ("EnvironmentReader", "kanon.SYM004.1"): 1,
    ("EnvironmentReader", "kanon.SYM004.2"): 2,
    ("FlushingEntity", "kanon.SYM078.1"): 1,
    ("FlushingEntityListener", "kanon.SYM078.2"): 1,
    ("Version20261229000000", "kanon.SYM080.1"): 1,
})


def report(output, first_key):
    """The JSON object in a tool's output that starts with `first_key`. Text before and after it is ignored."""
    start = re.search(r'\{\s*"' + first_key + '"', output)
    if start:
        try:
            return json.JSONDecoder().raw_decode(output[start.start():])[0]
        except ValueError:
            pass
    raise AssertionError(f"no complete JSON report in the tool output\n{output[-2000:]}")


def arkitect_pairs(output):
    """Counts of (class, rule id) over every violation in `phparkitect check --format=json`. A violation without an ID counts under its text."""
    pairs = collections.Counter()
    # PHP writes an empty map as [].
    for fqcn, items in (report(output, "totalViolations")["details"] or {}).items():
        for item in items:
            rule = re.search(r"because (SYM-\d+):", item["error"])
            pairs[fqcn.rsplit("\\", 1)[-1], rule.group(1) if rule else f"no rule ID: {item['error']}"] += 1
    return pairs


def phpstan_pairs(output):
    """Counts of (class, error identifier) over every error in `phpstan --error-format=json`. An error without an identifier counts under its text."""
    found = report(output, "totals")
    pairs = collections.Counter(("phpstan", f"no identifier: {error}") for error in found["errors"])
    # PHP writes an empty map as [].
    for path, in_file in (found["files"] or {}).items():
        for message in in_file["messages"]:
            pairs[os.path.basename(path)[:-len(".php")], message.get("identifier") or f"no identifier: {message['message']}"] += 1
    return pairs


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


class GateReportTest(unittest.TestCase):
    """The parsers of the two JSON reports and the expected rule IDs. Needs no Docker."""

    def arkitect(self, details, before="PHPArkitect\n", after=""):
        return arkitect_pairs(before + json.dumps({"totalViolations": 1, "details": details}) + after)

    def phpstan(self, files, errors=(), before="", after=""):
        return phpstan_pairs(before + json.dumps({"totals": {"errors": 0, "file_errors": 1}, "files": files, "errors": list(errors)}) + after)

    def test_arkitect_counts_rule_ids_per_class(self):
        item = {"error": "depends on X, but should not because SYM-036: Controllers MUST NOT.", "line": 9}
        self.assertEqual({("Show", "SYM-036"): 2}, dict(self.arkitect({"Desk\\Show": [item, item]})))

    def test_arkitect_ignores_braces_after_the_report(self):
        item = {"error": "because SYM-030: No."}
        self.assertEqual({("Show", "SYM-030"): 1}, dict(self.arkitect({"Desk\\Show": [item]}, after="\nWarning: {closure} }\n")))

    def test_arkitect_shows_a_violation_without_a_rule_id(self):
        self.assertEqual({("Show", "no rule ID: should be final because we say so"): 1},
                         dict(self.arkitect({"Desk\\Show": [{"error": "should be final because we say so"}]})))

    def test_arkitect_reads_an_empty_report(self):
        self.assertEqual({}, dict(self.arkitect([])))

    def test_phpstan_counts_identifiers_per_class(self):
        message = {"message": "Calling find() is forbidden", "line": 3, "identifier": "kanon.SYM059.1"}
        self.assertEqual({("Find", "kanon.SYM059.1"): 2},
                         dict(self.phpstan({"/app/Desk/Find.php": {"errors": 2, "messages": [message, message]}}, before="Note {x}\n", after="\n{y}\n")))

    def test_phpstan_shows_a_message_without_an_identifier(self):
        self.assertEqual({("Find", "no identifier: Syntax error"): 1},
                         dict(self.phpstan({"/app/Desk/Find.php": {"errors": 1, "messages": [{"message": "Syntax error", "line": 3}]}})))

    def test_phpstan_shows_errors_outside_any_file(self):
        self.assertEqual({("phpstan", "no identifier: Child process error"): 1}, dict(self.phpstan([], errors=["Child process error"])))

    def test_phpstan_reads_an_empty_report(self):
        self.assertEqual({}, dict(self.phpstan([])))

    def test_output_without_a_full_report_is_shown(self):
        for parse, start in ((arkitect_pairs, '{"totalViolations":1,'), (phpstan_pairs, '{"totals":{},')):
            for output in ("Fatal error: out of memory", start + " Fatal error: out of memory"):
                with self.subTest(parse=parse.__name__, output=output), self.assertRaisesRegex(AssertionError, "Fatal error: out of memory"):
                    parse(output)

    def test_expected_rule_ids_are_the_compiled_ones(self):
        compiled = {tool: set(ids) for tool, ids, _ in compile_kanon.TARGETS}
        self.assertEqual({"phparkitect": {rule for _, rule in EXPECTED_ARKITECT},
                          "phpstan": {re.sub(r"kanon\.([A-Z]+)(\d+)\.\d+", r"\1-\2", rule) for _, rule in EXPECTED_PHPSTAN}}, compiled)


@unittest.skipUnless(os.environ.get("SYMFONY_TEMPLATE_GATES") == "1", "set SYMFONY_TEMPLATE_GATES=1 to run the Docker gate run")
class GateRunTest(unittest.TestCase):
    maxDiff = None  # a finding without a rule ID shows its text in the diff

    def run_wiring_fault(self, repo, steps, namespace):
        """Adds a listener that gets a service of the wrong type. The container compiles, so only `lint:container` reports it."""
        folder = os.path.join(repo, namespace, "Health", "WiringFault")
        new_repo.copy_tree(WIRING_FAULT, folder, {"{{PRODUCT_NAMESPACE}}": namespace})
        command = next(command for section, step, command in steps if (section, step) == ("checks", "phpstan"))
        r = subprocess.run(command, shell=True, cwd=repo, capture_output=True, text=True)
        shutil.rmtree(folder)
        output = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, f"phpstan passed with the wiring fault\n{output[-2000:]}")
        self.assertIn('Cache for the "dev" environment (debug=true) was successfully warmed.', output)
        self.assertRegex(output, r"Invalid definition for service[\s\S]*MiswiredListener::__construct\(\)")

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
            output = r.stdout + r.stderr
            reported = parse(output)
            print(f"{step} reported:\n" + "\n".join(f"  {cls} {rule} x{count}" for (cls, rule), count in sorted(reported.items())))
            self.assertEqual(dict(expected), dict(reported), f"{step}: expected pairs on the left, reported on the right\n{output[-2000:]}")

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
                    self.run_wiring_fault(repo, steps, new_repo.studly(name))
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
