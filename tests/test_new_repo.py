"""Dry run: build sample repositories from the template and inspect them. No Docker needed."""
import importlib.util, json, os, re, shutil, subprocess, sys, tempfile, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import git_settings  # turns off the background maintenance of Git

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SCRIPT = os.path.join(REPO, "scripts", "new-repo.py")
TEMPLATE = os.path.join(REPO, "template")
EM_DASH = chr(0x2014)
TOKEN_RE = re.compile(r"\{\{[A-Z][A-Z0-9_]*\}\}")
SYNC_SOURCE_URL = "https://github.com/codysseydev/codyssey-skills"
SYNC_CACHE_PATH = ".cache/codyssey-skills"
# The manifest records the repository its pin belongs to; other scripts read this shape.
MANIFEST_REPOSITORY = '"repository": "codysseydev/codyssey-skills"'
KANON_HEADER_RE = re.compile(r'<!-- Generated from kanon/catalog/[a-z0-9-]+\.json in codysseydev/codyssey-skills by "node kanon/scripts/catalog\.mjs generate"\. Do not edit by hand\. -->')

spec = importlib.util.spec_from_file_location("new_repo", SCRIPT)
new_repo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(new_repo)


def make(target, extra=(), name="Sample Product", slug="sample-product"):
    return subprocess.run(
        [sys.executable, SCRIPT, "--name", name, "--slug", slug, "--pitch", "One line.",
         "--target", target, "--date", "2026-11-19", *extra],
        capture_output=True, text=True)


def all_paths(root):
    for base, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in dirs + files:
            yield os.path.join(base, name)


def file_texts(root):
    for path in all_paths(root):
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    yield path, f.read()
            except UnicodeDecodeError:
                continue


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def skill_paths(repo):
    """Repo-relative paths of the Kanon skill files the product manifest lists."""
    with open(os.path.join(repo, "scripts", "rules-manifest.json"), encoding="utf-8") as f:
        files = json.load(f).get("skills", {}).get("files", {})
    return {os.path.join(".claude", "skills", *p.split("/")) for p in files}


def published_port_entries(compose):
    """Every non-blank, non-comment line inside every `ports:` key of a Compose file, stripped. Plain line scan,
    no YAML parser: it reads a block list, a long-form list and an inline `ports: [..]`, with blank lines,
    comments and `ports :` allowed. It does not resolve anchors, merge keys or `extends`."""
    entries, key_indent = [], None
    for line in compose.splitlines():
        text = line.strip()
        indent = len(line) - len(line.lstrip())
        if key_indent is not None and text and not text.startswith("#") \
                and (indent < key_indent or (indent == key_indent and not text.startswith("-"))):
            key_indent = None
        match = re.match(r"ports\s*:(.*)$", text) if key_indent is None else None
        if match:
            key_indent = indent
            rest = match.group(1).strip()
            if rest and not rest.startswith("#"):
                entries.append(rest)
        elif key_indent is not None and text and not text.startswith("#"):
            entries.append(text)
    return entries


class NewRepoTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = os.path.join(self.tmp.name, "sample-product")

    def build(self, extra=("--no-git",)):
        r = make(self.repo, extra)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def test_1_no_tokens_left(self):
        self.build(["--modules", "Orders,Billing", "--no-git"])
        for path in all_paths(self.repo):
            self.assertIsNone(TOKEN_RE.search(os.path.basename(path)), path)
        for path, text in file_texts(self.repo):
            self.assertIsNone(TOKEN_RE.search(text), path)

    def test_2_module_list_has_the_modules(self):
        self.build(["--modules", "Orders,Billing", "--no-git"])
        text = read(os.path.join(self.repo, "modules.php"))
        self.assertIn("'namespace' => 'SampleProduct',", text)
        for module in ("Health", "Orders", "Billing"):
            self.assertIn(f"        '{module}',\n", text)
            folder = os.path.join(self.repo, "SampleProduct", module)
            self.assertTrue(os.path.isfile(os.path.join(folder, f"{module.lower()}-services.php")), module)
            self.assertTrue(os.path.isfile(os.path.join(folder, f"{module.lower()}-routes.php")), module)
            self.assertTrue(os.path.isdir(os.path.join(folder, "Migrations")), module)
        test = os.path.join(self.repo, "SampleProduct", "Orders", "Tests", "OrdersModuleTest.php")
        self.assertIn("namespace SampleProduct\\Orders\\Tests;", read(test))
        self.assertIn("'module.orders'", read(test))
        self.assertIn("'module.orders', true", read(os.path.join(self.repo, "SampleProduct", "Orders", "orders-services.php")))

    def test_3_default_module_list_is_health_only(self):
        self.build()
        text = read(os.path.join(self.repo, "modules.php"))
        self.assertEqual(re.findall(r"^        '(\w+)',$", text, re.M), ["Health"])

    def test_4_namespace_override(self):
        self.build(["--namespace", "Acme", "--no-git"])
        self.assertTrue(os.path.isdir(os.path.join(self.repo, "Acme", "Health")))
        self.assertIn('"Acme\\\\": "Acme/"', read(os.path.join(self.repo, "composer.json")))

    def test_5_composer_json_valid_with_quotes_in_pitch(self):
        r = make(self.repo, ["--no-git"], name="Quote Co")
        self.assertEqual(r.returncode, 0, r.stderr)
        shutil_target = os.path.join(self.tmp.name, "q")
        r = subprocess.run([sys.executable, SCRIPT, "--name", "Q", "--slug", "q", "--pitch", 'Say "hi" \\ there.',
                            "--target", shutil_target, "--no-git"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        composer = json.loads(read(os.path.join(shutil_target, "composer.json")))
        self.assertEqual(composer["description"], 'Say "hi" \\ there.')
        self.assertEqual(composer["name"], "q/q")

    def test_6_lock_hash_matches_composer_json(self):
        self.build()
        composer = json.loads(read(os.path.join(self.repo, "composer.json")))
        lock = json.loads(read(os.path.join(self.repo, "composer.lock")))
        self.assertEqual(lock["content-hash"], new_repo.content_hash(composer))

    def test_7_recipe_shape(self):
        self.build()
        text = read(os.path.join(self.repo, ".factory", "recipe.yml"))
        lines = text.splitlines()
        self.assertEqual(lines[0], "version: 1")
        section = None
        checks = []
        for line in lines[1:]:
            if re.fullmatch(r"(setup|checks|teardown):", line):
                section = line[:-1]
            elif m := re.fullmatch(r"  - name: ([a-z-]+)", line):
                if section == "checks":
                    checks.append(m.group(1))
            else:
                self.assertRegex(line, r"    run: \S.*", line)
                self.assertIn("-p sample-product-factory -f docker-compose.factory.yml", line)
        self.assertEqual(checks, ["cs", "arkitect", "phpstan", "rector", "tests"])
        factory = read(os.path.join(self.repo, "docker-compose.factory.yml"))
        self.assertNotRegex(factory, r"^\s*(ports|container_name):", "factory compose must not bind ports or name containers")

    def test_8_no_private_leftovers(self):
        self.build()
        pattern = re.compile(r"codyssey|statamic|lemon|zernio|cloudflare", re.I)
        for path in all_paths(self.repo):
            self.assertIsNone(pattern.search(os.path.relpath(path, self.repo)), path)
        synced = skill_paths(self.repo)
        for path, text in file_texts(self.repo):
            rel = os.path.relpath(path, self.repo)
            if path.endswith("composer.lock") or rel in synced:
                # Narrow exemption: the Kanon skill files the manifest lists, copied byte for byte.
                continue
            if rel == os.path.join("scripts", "sync-rules.py"):
                # Narrow exemption: the public Kanon source URL and its cache path, nothing else.
                text = text.replace(SYNC_SOURCE_URL, "").replace(SYNC_CACHE_PATH, "")
            if rel == os.path.join("scripts", "rules-manifest.json"):
                # Narrow exemption: the repository name of the pin, nothing else.
                text = text.replace(MANIFEST_REPOSITORY, "")
            if os.path.dirname(rel) == os.path.join(".ai", "rules"):
                # Narrow exemption: the generated-header line the Kanon source writes into every reference; any other mention still fails.
                text = KANON_HEADER_RE.sub("", text)
            self.assertIsNone(pattern.search(text), path)
        for private in (".env", "auth.json", "patches.lock.json"):
            self.assertFalse(os.path.exists(os.path.join(self.repo, private)), private)

    def test_8b_sync_script_and_manifest_name_the_source_only_as_allowed(self):
        # The shipped script names the public Kanon source repo by URL and cache path, the manifest by
        # the repository of its pin. Nothing else in either.
        self.build()
        manifest = read(os.path.join(self.repo, "scripts", "rules-manifest.json"))
        self.assertEqual(1, manifest.count(MANIFEST_REPOSITORY))
        self.assertNotRegex(manifest.replace(MANIFEST_REPOSITORY, ""), re.compile(r"codyssey", re.I))
        text = read(os.path.join(self.repo, "scripts", "sync-rules.py"))
        self.assertIn(SYNC_SOURCE_URL, text)
        stripped = text.replace(SYNC_SOURCE_URL, "").replace(SYNC_CACHE_PATH, "")
        self.assertNotRegex(stripped, re.compile(r"codyssey", re.I))

    def test_8c_product_carries_third_party_notices_and_no_license(self):
        """The notices cover files that every product contains. The license of a product is its owner's choice."""
        self.build()
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "THIRD_PARTY_NOTICES.md")))
        self.assertFalse(os.path.exists(os.path.join(self.repo, "LICENSE")))

    def test_9_no_em_dash(self):
        self.build()
        # The text files (.ai, .claude, openspec, docs, CLAUDE.md, AGENTS.md) have their own author
        # and carry upstream OpenSpec wording, so they are out of scope here.
        skip = {".ai", ".claude", "openspec", "docs", "CLAUDE.md", "AGENTS.md"}
        for root in (self.repo, TEMPLATE, os.path.join(REPO, "module-template"), os.path.join(REPO, "scripts")):
            for path in all_paths(root):
                if os.path.relpath(path, root).split(os.sep)[0] in skip:
                    continue
                self.assertNotIn(EM_DASH, os.path.basename(path), path)
                if os.path.isfile(path):
                    try:
                        text = read(path)
                    except UnicodeDecodeError:
                        continue
                    self.assertNotIn(EM_DASH, text, path)

    def test_10_git_first_commit(self):
        self.build(())
        log = subprocess.run(["git", "log", "--format=%s"], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(log.stdout.strip(), "Create the Sample Product repo from the Symfony template")

    def test_11_no_git_flag(self):
        self.build()
        self.assertFalse(os.path.exists(os.path.join(self.repo, ".git")))

    def test_12_refuses_non_empty_target(self):
        os.makedirs(self.repo)
        with open(os.path.join(self.repo, "keep.txt"), "w") as f:
            f.write("mine")
        r = make(self.repo)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(os.listdir(self.repo), ["keep.txt"])

    def test_13_bad_input_exits_2(self):
        for extra, kwargs in ((["--modules", "orders"], {}), (["--modules", "Orders,orders"], {}),
                              (["--modules", "Health"], {}), (["--modules", "Framework"], {}),
                              (["--modules", "Symfony"], {}), (["--modules", "Doctrine"], {}), (["--modules", "Var"], {}),
                              (["--namespace", "Doctrine"], {}), (["--namespace", "Vendor"], {}),
                              (["--date", "yesterday"], {}), ([], {"slug": "Bad Slug"}),
                              ([], {"name": 'Has "quote"'}), ([], {"name": "Bob's Desk"}), ([], {"name": "Fish & Chips"}),
                              ([], {"name": "A<B"}), ([], {"name": "A>B"}),
                              ([], {"slug": "a-"}), ([], {"slug": "a--b"}), (["--namespace", "Framework"], {})):
            target = os.path.join(self.tmp.name, "bad")
            r = make(target, extra, **kwargs)
            self.assertEqual(r.returncode, 2, (extra, kwargs, r.stderr))
            self.assertFalse(os.path.exists(target), (extra, kwargs))

    def test_14_template_keeps_sibling_paths_out_of_scope(self):
        # The text files are written by another author; the generator must carry them over.
        self.build()
        for rel in ("CLAUDE.md", "AGENTS.md", ".claude", ".ai", "openspec", "docs"):
            self.assertTrue(os.path.exists(os.path.join(self.repo, rel)), rel)
        self.assertTrue(os.path.islink(os.path.join(self.repo, ".claude", "rules")))
        self.assertEqual(os.readlink(os.path.join(self.repo, ".claude", "rules")), "../.ai/rules")

    def test_16_workflows_sit_in_the_generated_repo_only(self):
        self.build()
        for name in ("cs", "arkitect", "phpstan", "rector", "phpunit"):
            self.assertTrue(os.path.isfile(os.path.join(self.repo, ".github", "workflows", f"{name}.yml")), name)
        self.assertFalse(os.path.exists(os.path.join(REPO, ".github")), "the template repo itself has no workflows")

    def test_16b_images_workflows_and_readme_name_one_php_version(self):
        images = re.findall(r"^FROM serversideup/php:(\d+\.\d+)-[a-z-]+-(v[\d.]+) AS", read(os.path.join(TEMPLATE, "Dockerfile")), re.M)
        self.assertEqual(len(images), 2)
        self.assertEqual(len(set(images)), 1, images)
        workflows = os.path.join(TEMPLATE, ".github", "workflows")
        for name in os.listdir(workflows):
            self.assertEqual(re.findall(r"""php-version:\s*['"]?([\w.]+)""", read(os.path.join(workflows, name))), [images[0][0]], name)
        readme, dockerfile = read(os.path.join(REPO, "README.md")), read(os.path.join(TEMPLATE, "Dockerfile"))
        self.assertIn(f"new product repository: PHP {images[0][0]}, ", readme)
        self.assertEqual(re.findall(r"workflows run PHP (\d+\.\d+)", readme), [images[0][0]])
        # The phpredis notes may go one day. While they are there, they name the image in use.
        notes = re.findall(r"(\d+\.\d+) images of (?:`serversideup/php` )?(v[\d.]*\d)", readme + dockerfile)
        self.assertLessEqual(set(notes), set(images))

    def test_17_no_laravel_leftovers(self):
        self.build()
        pattern = re.compile(r"Illuminate|artisan|Pint|Eloquent|Laravel|Larastan", re.I)
        skip = {".ai", ".claude/skills/openspec-apply-change", ".claude/skills/openspec-archive-change",
                ".claude/skills/openspec-explore", ".claude/skills/openspec-propose", ".claude/skills/openspec-sync-specs",
                "composer.lock",
                # Generated. kanon-compile copies the rule classes of every stack, and the neon registers only this stack's.
                "kanon-phpstan-rules.php",
                # A notice has to name the project its files come from.
                "THIRD_PARTY_NOTICES.md"}
        synced = skill_paths(self.repo)
        for path, text in file_texts(self.repo):
            rel = os.path.relpath(path, self.repo)
            if rel in synced or any(rel == k or rel.startswith(k + os.sep) for k in skip):
                continue
            self.assertIsNone(pattern.search(text), rel)

    def test_18_module_services_and_routes_are_imported_from_modules_php(self):
        self.build(["--modules", "Orders", "--no-git"])
        for name in ("services", "routes"):
            text = read(os.path.join(self.repo, "config", f"{name}.php"))
            self.assertIn("modules.php", text)
            self.assertIn(f"-{name}.php", text)

    def test_15_template_gitignore_ignores_worktrees(self):
        self.assertIn("/.claude/worktrees", read(os.path.join(TEMPLATE, ".gitignore")))

    def fake_skills(self):
        """A git repo built from the product's own rule copies (frontmatter stripped, body at the manifest
        source), its skill files at kanon/<path> and a stack-set file, whose commit becomes the product's pin.
        The manifest sha256 values stay as shipped."""
        path = os.path.join(self.repo, "scripts", "rules-manifest.json")
        manifest = json.loads(read(path))
        fake = os.path.join(self.tmp.name, "fake-skills")

        def put(rel, data):
            dest = os.path.join(fake, rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as f:
                f.write(data)

        for rule in manifest["rules"]:
            with open(os.path.join(self.repo, ".ai", "rules", rule["file"]), "rb") as f:
                data = f.read()
            m = re.match(rb"---\npaths:\n(?:  - \"[^\n]*\"\n)+---\n\n", data)
            self.assertIsNotNone(m, rule["file"])
            put(rule["source"], data[m.end():])
        for rel in manifest["skills"]["files"]:
            with open(os.path.join(self.repo, ".claude", "skills", *rel.split("/")), "rb") as f:
                put("kanon/" + rel, f.read())
        put("playbooks/scripts/stack-sets.json", json.dumps({
            "exclude": {"dirs": ["tests", "fixtures"], "suffixes": [".test.mjs"]},
            "stacks": {manifest["skills"]["stack"]: {"skills": ["symfony-kanon", "kanon-pr-audit"],
                                                      "siblings": ["core-kanon", "php-kanon"]}}}).encode())

        def git(*args):
            return subprocess.run(
                ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                 "-c", "core.autocrlf=false", *args],
                cwd=fake, check=True, capture_output=True, text=True).stdout.strip()

        git("init", "--quiet")
        git("add", "-A")
        git("commit", "--quiet", "-m", "rules")
        manifest["source"]["commit"] = git("rev-parse", "HEAD")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        return fake

    def run_sync(self, *flags):
        env = {k: v for k, v in os.environ.items() if k != "KANON_SKILLS_DIR"}
        return subprocess.run([sys.executable, os.path.join("scripts", "sync-rules.py"), *flags],
                              cwd=self.repo, capture_output=True, text=True, env=env)

    def test_19_product_ships_sync_script_and_manifest(self):
        self.build()
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "scripts", "sync-rules.py")))
        manifest = read(os.path.join(self.repo, "scripts", "rules-manifest.json"))
        self.assertNotIn("{{", manifest)
        self.assertEqual("Sample" + "Product", json.loads(manifest)["rules"][0]["paths"][0].split("/")[0])

    def test_20_shipped_sync_script_checks_clean_in_a_product(self):
        self.build()
        run = self.run_sync("--check")
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    def test_21_local_rule_survives_sync_in_a_product(self):
        self.build()
        fake = self.fake_skills()
        rules = os.path.join(self.repo, ".ai", "rules")
        local = os.path.join(rules, "local-foo.md")
        with open(local, "w", encoding="utf-8", newline="") as f:
            f.write("# Local\n\nProduct decision.\n")
        before = read(local)
        with open(os.path.join(rules, "php-core.md"), "a", encoding="utf-8") as f:
            f.write("edited\n")
        self.assertEqual(1, self.run_sync("--check", "--skills", fake).returncode)
        run = self.run_sync("--skills", fake)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        self.assertEqual(before, read(local))
        self.assertNotIn("edited", read(os.path.join(rules, "php-core.md")))
        run = self.run_sync("--check", "--skills", fake)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        mine = os.path.join(self.repo, ".claude", "skills", "my-skill", "SKILL.md")
        os.makedirs(os.path.dirname(mine))
        with open(mine, "w", encoding="utf-8", newline="") as f:
            f.write("# Mine\n")
        drifted = os.path.join(self.repo, ".claude", "skills", "symfony-kanon", "SKILL.md")
        good = read(drifted)
        with open(drifted, "a", encoding="utf-8") as f:
            f.write("edited\n")
        run = self.run_sync("--check", "--skills", fake)
        self.assertEqual(1, run.returncode)
        self.assertIn(".claude/skills/symfony-kanon/SKILL.md", run.stderr)
        self.assertEqual(1, self.run_sync("--check").returncode)
        run = self.run_sync("--skills", fake)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        self.assertEqual(good, read(drifted))
        self.assertEqual("# Mine\n", read(mine))
        run = self.run_sync("--check", "--skills", fake)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    def test_22_cache_dirs_never_reach_a_product(self):
        # Uses a temp copy of the template tree, so the real template is never touched.
        src = os.path.join(self.tmp.name, "tpl")
        os.makedirs(os.path.join(src, ".cache", "codyssey-skills"))
        os.makedirs(os.path.join(src, "sub", ".cache"))
        for rel in ("keep.txt", os.path.join(".cache", "codyssey-skills", "x.md"), os.path.join("sub", ".cache", "y.md")):
            with open(os.path.join(src, rel), "w", encoding="utf-8") as f:
                f.write("x\n")
        dest = os.path.join(self.tmp.name, "out")
        new_repo.copy_tree(src, dest, {})
        self.assertEqual(["keep.txt", "sub"], sorted(os.listdir(dest)))
        self.assertEqual([], os.listdir(os.path.join(dest, "sub")))
        os.makedirs(os.path.join(dest, ".cache"))
        with open(os.path.join(dest, ".cache", "t.md"), "w", encoding="utf-8") as f:
            f.write("{{PRODUCT_NAME}}\n")
        self.assertEqual([], new_repo.leftover_tokens(dest))

    def test_23_template_gitignore_ignores_cache(self):
        self.assertIn("/.cache", read(os.path.join(TEMPLATE, ".gitignore")).splitlines())

    def test_24_kanon_header_is_the_only_codyssey_mention_in_rules(self):
        self.build()
        manifest = json.loads(read(os.path.join(self.repo, "scripts", "rules-manifest.json")))["rules"]
        for rule in manifest:
            text = read(os.path.join(self.repo, ".ai", "rules", rule["file"]))
            self.assertEqual(1, len(KANON_HEADER_RE.findall(text)), rule["file"])
            self.assertNotRegex(KANON_HEADER_RE.sub("", text), re.compile(r"codyssey", re.I), rule["file"])

    def test_25_dev_stack_is_reachable_as_slug_test_and_localhost_and_labelled_per_product(self):
        self.build()
        compose = read(os.path.join(self.repo, "docker-compose.dev.yml"))
        router = "symfony-sample-product"
        self.assertIn(f'"traefik.http.routers.{router}.rule=Host(`sample-product.test`) || Host(`localhost`)"', compose)
        for suffix in (f"routers.{router}.entrypoints=web", f"routers.{router}.service={router}",
                       f"services.{router}.loadbalancer.server.port=8080",
                       f"services.{router}.loadbalancer.server.scheme=http"):
            self.assertIn(f'"traefik.http.{suffix}"', compose)
        self.assertIn('"product.slug=sample-product"', compose)
        self.assertNotRegex(compose, r"traefik\.http\.(routers|services)\.symfony\.", "router and service names must carry the slug")
        self.assertNotIn("HostRegexp", compose)
        traefik = read(os.path.join(self.repo, ".infrastructure", "conf", "traefik", "dev", "traefik.yml"))
        self.assertIn('constraints: "Label(`product.slug`, `sample-product`)"', traefik)

    def test_25b_dev_stack_publishes_mysql_redis_and_mailpit_on_localhost_only(self):
        """MySQL (password root), Redis (no password) and Mailpit (no login) are for the developer's own machine,
        so their host ports bind 127.0.0.1. Port 8000 stays published on every interface so that another device
        which resolves <slug>.test to this machine can open the app."""
        self.build()
        compose = read(os.path.join(self.repo, "docker-compose.dev.yml"))
        expected = ['- "8000:80"', '- "127.0.0.1:8025:8025"', '- "127.0.0.1:${FORWARD_DB_PORT:-3306}:3306"',
                    '- "127.0.0.1:${FORWARD_REDIS_PORT:-6379}:6379"']
        message = ("Every published port in docker-compose.dev.yml is listed here. Bind a new port to 127.0.0.1 "
                   "and add it to this list; only the app port 8000 stays open on every interface.")
        self.assertEqual(expected, published_port_entries(compose), message)
        base = read(os.path.join(self.repo, "docker-compose.yml"))
        self.assertEqual([], published_port_entries(base), "docker-compose.yml publishes no ports; " + message)

    def test_26_cors_is_configured_for_one_exact_frontend_origin(self):
        self.build()
        bundles = read(os.path.join(self.repo, "config", "bundles.php"))
        self.assertIn("use Nelmio\\CorsBundle\\NelmioCorsBundle;", bundles)
        self.assertIn("NelmioCorsBundle::class => ['all' => true],", bundles)
        config = read(os.path.join(self.repo, "config", "packages", "nelmio_cors.php"))
        self.assertIn("'^/api/' => [", config)
        self.assertIn("'allow_origin' => ['%env(frontend_origin:FRONTEND_URL)%'],", config)
        self.assertIn("'allow_credentials' => true,", config)
        self.assertEqual(2, config.count("'origin_regex' => false,"))
        self.assertNotIn("'*'", config.replace("'^/api/'", ""), "no wildcard in the CORS config")
        self.assertTrue(os.path.isfile(os.path.join(self.repo, "Framework", "Cors", "FrontendOriginEnvProcessor.php")))
        composer = json.loads(read(os.path.join(self.repo, "composer.json")))
        self.assertIn("nelmio/cors-bundle", composer["require"])
        lock = json.loads(read(os.path.join(self.repo, "composer.lock")))
        self.assertIn("nelmio/cors-bundle", [p["name"] for p in lock["packages"]])
        env_example = read(os.path.join(self.repo, ".env.example"))
        self.assertIn("\nFRONTEND_URL=http://localhost:3000\n", env_example)
        phpunit = read(os.path.join(self.repo, "phpunit.xml"))
        self.assertRegex(phpunit, r'<env name="FRONTEND_URL" value="http://localhost:3999"')
        self.assertNotIn("FRONTEND_URL", read(os.path.join(self.repo, ".env.ci")), "CI runs with no frontend origin")

    def test_27_product_ships_the_kanon_skills_and_config(self):
        self.build()
        skills = os.path.join(self.repo, ".claude", "skills")
        for rel in ("symfony-kanon/SKILL.md", "kanon-pr-audit/scripts/findings.mjs", "core-kanon/references/core.md",
                    "php-kanon/references/php-core.md"):
            self.assertTrue(os.path.isfile(os.path.join(skills, *rel.split("/"))), rel)
        for name in ("standards-discovery", "laravel-kanon"):
            self.assertFalse(os.path.exists(os.path.join(skills, name)), name)
        for path in all_paths(skills):
            self.assertFalse(path.endswith(".test.mjs"), path)
            self.assertNotIn(os.sep + "fixtures", path)
        listed = {os.path.relpath(p, self.repo) for p in all_paths(skills)
                  if os.path.isfile(p) and os.path.relpath(p, skills).split(os.sep)[0] in
                  {"symfony-kanon", "kanon-pr-audit", "core-kanon", "php-kanon"}}
        self.assertEqual(skill_paths(self.repo), listed)
        yml = read(os.path.join(self.repo, ".ai", "kanon.yml"))
        self.assertRegex(yml, r"(?m)^mode: canon-first$")
        self.assertNotIn("overlay", yml)
        run = self.run_sync("--check")
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)

    @unittest.skipUnless(shutil.which("node"), "node is not installed: skipping the shipped findings.mjs run")
    def test_28_shipped_audit_script_runs_in_a_product(self):
        self.build(())
        scratch = os.path.join(self.tmp.name, "audit")
        os.makedirs(scratch)
        empty = os.path.join(scratch, "input.jsonl")
        open(empty, "w").close()
        skills = os.path.join(".claude", "skills")
        head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, capture_output=True, text=True).stdout.strip()
        run = subprocess.run(
            ["node", os.path.join(skills, "kanon-pr-audit", "scripts", "findings.mjs"), "--framework", "symfony",
             *(a for name in ("core-kanon", "php-kanon", "symfony-kanon") for a in ("--references", os.path.join(skills, name, "references"))),
             "--kanon-yml", os.path.join(".ai", "kanon.yml"), "--families", "none", "--base", head, "--head", head,
             "--repo", ".", "--input", empty, "--out-json", os.path.join(scratch, "findings.json"),
             "--out-report", os.path.join(scratch, "report.md")],
            cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(0, run.returncode, run.stdout + run.stderr)
        self.assertIn("canon-first", read(os.path.join(scratch, "report.md")))


if __name__ == "__main__":
    unittest.main()
