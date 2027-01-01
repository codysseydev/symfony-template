# Symfony template

Template repository for the software factory. `scripts/new-repo.py` copies `template/` into a new product repository: PHP 8.6, Symfony 8.2, modules as root namespaces (no `src/` folder), two sample slices, and five gates that run in Docker.

## Prerequisites

- Node 20 or newer on the machine that runs `/preflight`. The Kanon audit step runs `kanon-pr-audit/scripts/findings.mjs` on the host, not in Docker.
- Node 22.18 or newer on the 22 line, or 24.2 or newer, for whoever changes this template. `scripts/compile-kanon.py` and its test run the Kanon compiler. Products never run it.
- python3 for `scripts/sync-rules.py`. The skills hold no Python.
- A skill with the same name in `~/.claude/skills/` wins over the project copy in `.claude/skills/`. A developer with an older personal copy of `kanon-pr-audit` or `symfony-kanon` runs that one, so remove or update it.

## Make a repository

```
python3 scripts/new-repo.py --name "Sample Product" --slug sample-product \
    --pitch "One line." --target ../sample-product --modules Orders,Billing
```

The target must be missing or empty. The script fills the tokens, refuses to finish if any `{{TOKEN}}` is left, runs `git init` and makes the first commit. Exit code 2 means bad input.

| Flag | Meaning |
|------|---------|
| `--name` | Product name. No double quote, backslash, dollar sign, apostrophe, `&`, `<` or `>`. |
| `--slug` | Lowercase letters, digits and single hyphens, no trailing hyphen. Names the Compose project `<slug>-factory`. |
| `--pitch` | One line. |
| `--target` | Directory to create. |
| `--namespace` | PHP namespace and folder for the product modules. Default: StudlyCase of `--name`. |
| `--modules` | Comma-separated StudlyCase names. Each gets an empty module: a services file, a routes file, a `Migrations/` folder and one passing test. |
| `--date` | `YYYY-MM-DD`, default today. |
| `--no-git` | Skip `git init` and the first commit. |

`--namespace` and `--modules` reject `Framework`, `Tests`, `Tools`, `App`, `Symfony`, `Doctrine`, `Bin`, `Config`, `Public`, `Var`, `Docs`, `Openspec` and `Vendor`. `--modules` also rejects `Health`, which the template already has.

## Tokens

| Token | Filled with |
|-------|-------------|
| `{{PRODUCT_NAME}}` | `--name` |
| `{{PRODUCT_SLUG}}` | `--slug` |
| `{{PRODUCT_PITCH}}` | `--pitch` |
| `{{PRODUCT_NAMESPACE}}` | `--namespace` |
| `{{DATE}}` | `--date` |

Folder and file names may carry tokens. `module-template/` is the stub for one `--modules` entry and uses `{{MODULE}}` and `{{MODULE_LOWER}}`.

## What the generated repository has

- `modules.php`: the one list of modules. The service config, the route config, the Doctrine mapping and migrations config, PHPArkitect, PHPStan, Rector and PHP CS Fixer read it. PHPUnit scans the namespace folder, and `ModuleListTest` fails when the folder and the list disagree, when a module lacks its files, or when the kernel does not load them.
- A module is a folder with `<module>-services.php`, `<module>-routes.php`, `Migrations/` and its slices. Entities live in the slice that owns them.
- `Health/GetStatus`: the sample read slice. A query, its handler on `query.bus`, a controller that asks `Framework\Bus\QueryBus`, a resource and a functional test that needs MySQL.
- `Health/RecordHeartbeat`: the sample write slice, with no route. A command and its handler, an entity and its repository, `HeartbeatRecordedEvent`, a listener on `event.bus`, a migration, a Foundry factory and tests that prove the listener runs after the commit.
- `Framework/`: the kernel, `CommandBus` (over `command.bus`, with the `validation` then `doctrine_transaction` middleware), `QueryBus` (over `query.bus`), `EventBus` (over `event.bus`, which allows an event with no listener and always adds `DispatchAfterCurrentBusStamp`, so listeners run after the command commits), an empty schedule, `Cors\FrontendOriginEnvProcessor` (reads `FRONTEND_URL` for the CORS origin), and a compiler pass that keeps `Tests/` folders out of the Doctrine mapping scan, so a production install without dev packages loads. `Framework/Migrations/` creates `messenger_messages`, the MySQL table of the Messenger failure transport `failed`: a message that still fails on `async` after its retries is kept there. See "Failed messages" in the product's `docs/ARCHITECTURE.md`.
- Packages for the rules that need them: security-bundle, validator, serializer and http-client, and for tests Foundry (database tests carry `#[ResetDatabase]`) and messenger-test. `symfony/webhook`, `symfony/mailer` and `symfony/rate-limiter` stay out until a product needs them.
- `.factory/recipe.yml`: setup, checks and teardown. Checks run in Docker with a dedicated Compose file and project name, publish no host ports and do not touch a running dev stack.
- Gates: `php-cs-fixer fix --dry-run` (`@Symfony`, then `@PER-CS3x0`, imports sorted alphabetically), `phparkitect check`, `phpstan` at level max with phpstan-symfony and phpstan-doctrine (`composer phpstan` runs `lint:container` first, which reports a service that is passed where another type is expected, but not a scalar of the wrong type, a service registered only for `prod`, or a service that nothing uses), `rector --dry-run`, `phpunit` (suites Modules, Framework, Architecture). `composer gates` runs all five.
- Routes: `config/routes.php` sets the `/api` prefix once for every module, so `#[Route]` paths do not repeat it. `access_control` in `config/packages/security.php` makes every path under `/api` need a login, except `GET /api/health/status`. There is no login yet, so a new endpoint answers 401 until the product adds one or lists its path as `PUBLIC_ACCESS` above the `^/api/` entry. `async` has its `retry_strategy` written out (3 retries, 1000 ms, multiplier 2).
- Six configuration tests in `tests/Architecture`, for rules about configuration and routes, which PHPStan and PHPArkitect do not read. `ConfigurationTest` reads the prod settings as the project wrote them (`ProjectConfiguration`): SYM-038 (a firewall with a login has `login_throttling`), SYM-092 (message routing has no `*` key and no interface as a key), SYM-093 (each transport has a `retry_strategy` and a failure transport is set) and SYM-110 (`phpunit.xml` registers the Foundry extension). `RouteTest` boots the kernel: SYM-037 (module routes are under `/api` and their own paths do not repeat it) and SYM-062 (each POST, PUT, PATCH and DELETE route refuses a request without a login, except the routes in `PUBLIC_ROUTES`). SYM-038 and SYM-092 find nothing until a product adds a login or a routed message.
- Architecture rules: module isolation, framework isolation, class shape (controllers, handlers, commands, queries, events), console command naming (`#[AsCommand]` classes end in `ConsoleCommand`), exceptions (every product `*Exception` carries `#[WithHttpStatus]` or implements `HttpExceptionInterface`) and no container injection in product code.
- Dev stack: `docker-compose.yml` plus `docker-compose.dev.yml` (Traefik, PHP, MySQL 8.4, Redis, Mailpit, a `messenger:consume async` worker, a scheduler), started with `spin up`.
- CORS for a browser frontend: `nelmio/cors-bundle` answers `/api/` calls from one origin, read from `FRONTEND_URL`, with credentials. See [Frontend and CORS](#frontend-and-cors).
- PHP: the images and the workflows run PHP 8.6, and `composer.json` allows `^8.5`. That range does not prove that the code runs on 8.5. PHPStan reads it, but reports only new syntax. New functions and classes, such as `stream_last_errors()` and `new \Uri\Rfc3986\UriBuilder()`, pass every gate on 8.6 and stop on 8.5. `composer update` on the 8.6 image can also lock packages that need 8.6. PHP CS Fixer has no release that supports 8.6 yet, so `.php-cs-fixer.dist.php` calls `setUnsupportedPhpVersionAllowed(true)`. A comment there says when to remove it.
- A product that really runs on 8.5 has to check it there: set both `FROM` lines in `Dockerfile` and the `php-version` of the five workflows to 8.5, run `composer config platform.php 8.5.0` and then `composer update`, so that Composer locks only packages that install on 8.5, and run the gates and the tests on that image. A class that 8.5 does not have shows up only when a test runs the line that uses it.
- Before a product goes live on the image: the 8.6 images of `serversideup/php` v5.2.9 carry phpredis 6.3.0RC1, a release candidate. It is accepted for development and CI. Raise the image tag to one with a stable phpredis first (`php --ri redis` shows the version).
- GitHub Actions for the five gates, under `template/.github/workflows/`.
- `scripts/sync-rules.py` and `scripts/rules-manifest.json`: the product's own copy of the rule sync, run as `python3 scripts/sync-rules.py [--check | --update]`.
- Kanon skills in `.claude/skills/`: `symfony-kanon`, `kanon-pr-audit`, `core-kanon` and `php-kanon`, synced from the same pin as the rules. `/preflight` runs `/kanon-pr-audit` after the gates.
- `.ai/kanon.yml`: `mode: canon-first`, read by `kanon-pr-audit`.
- `kanon-phparkitect.php`, `kanon-phpstan.neon` and `kanon-phpstan-rules.php`: 19 Kanon rules compiled into the product's own gates. `phparkitect.php` includes the first (SYM-011, SYM-018, SYM-020, SYM-030, SYM-036, SYM-064, SYM-083, SYM-089) and `phpstan.neon` includes the second after `spaze/phpstan-disallowed-calls` (PHP-002, SYM-016, SYM-017, SYM-023, SYM-034, SYM-039, SYM-059, SYM-060, SYM-080, SYM-096, SYM-098). The third file holds the PHPStan rule classes that the neon registers. SYM-023 reads the parameter `event_class_names`, set to `*Event` in `PARAMS` of `scripts/compile-kanon.py`, the suffix `ClassShapeRules` uses for domain events. Route names follow SYM-034: `{module}.{resource}.{action}`, for example `health.status.show`. They are generated, so do not edit them. Running them needs neither Node nor a checkout of the Kanon source. In a handler, SYM-059 reports only `EntityRepository::find()`: it misses `EntityManagerInterface::find()`, and `find()` on a class that extends `ServiceEntityRepository`, which overrides it (SYM-083 reports such a `*Repository` class).

## Move a product that was made before the `/api` prefix

A product made earlier does not get these changes by itself. To take them over:

1. In one commit, add `->prefix('/api')` to the module import in `config/routes.php` and remove `/api` from every `#[Route]` path. With only one half done, paths become `/api/api/...` or lose `/api`. Run `php bin/console debug:router` before and after: the paths must be the same. A route that was outside `/api` before moves under it, so change that path on purpose or keep it out of the prefix. `RouteTest` (SYM-037) reports a module route outside `/api`, so a product that keeps one changes that test too.
2. Add `access_control` to `config/packages/security.php`. List every public path as `PUBLIC_ACCESS` first, then add `['path' => '^/api/', 'roles' => 'IS_AUTHENTICATED_FULLY']`, because every other path under `/api` then answers 401.
3. Write out `retry_strategy` on `async` in `config/packages/framework.php`.
4. Copy `tests/Architecture/ProjectConfiguration.php`, `ConfigurationTest.php` and `RouteTest.php`. Add the name of every route that is public on purpose and changes state to `PUBLIC_ROUTES` in `RouteTest.php`.

## Frontend and CORS

Run the frontend on `http://localhost:3000` and the API on `http://localhost:8000` (the Traefik port of `spin up`). Both are the host `localhost`, so they are the same site: a `SameSite=Lax` cookie set by the API is sent on the frontend's `fetch(..., {credentials: 'include'})` calls, and a cookie such as `XSRF-TOKEN` is readable by the frontend's JavaScript across ports. Open the browser as `localhost`, not `127.0.0.1`, or the origin no longer matches.

`FRONTEND_URL` in `.env` (default `http://localhost:3000` in `.env.example`) lists the frontend's exact origin: scheme, host and port, no trailing slash. `config/packages/nelmio_cors.php` allows that one origin on `/api/` with credentials and answers preflight requests. An empty `FRONTEND_URL` allows no origin. `*`, a path or a trailing slash makes the app throw, because a wildcard with credentials would let any site read the API with the visitor's cookies. The template has no session or login yet, so no cookie is set until a product adds one.

The dev Traefik routes `<slug>.test` and `localhost` to the PHP container. Router and service names carry the slug (`symfony-<slug>`), the PHP container has the label `product.slug=<slug>`, and `.infrastructure/conf/traefik/dev/traefik.yml` has `providers.docker.constraints` for that label, so this product's Traefik reads only its own containers. If a second product or any Traefik without such a constraint runs on the same Docker daemon, that Traefik registers this product's router too. The slug in the names avoids a name clash, but whichever unconstrained Traefik sees the `Host(`localhost`)` rule also claims it, and host port 8000 is published by one stack at a time. Stop the other stack, or give each Traefik the constraint, before you rely on `localhost:8000`.

## Test the template

```
python3 -m unittest discover -s tests
```

These tests build sample repositories and inspect them, and test the import sorter. They do not need Docker. `tests/test_kanon_checks.py` runs `scripts/compile-kanon.py --check` with Node, and fetches the pinned commit into `template/.cache/codyssey-skills` once unless `KANON_SKILLS_DIR` names a checkout that has it. That comparison skips only when Node is missing or the source repository cannot be reached. It fails when the repository answers but lacks the pinned commit.

The gate run builds three repositories (namespaces that sort before Doctrine, between Framework and Symfony, and after Tests) and runs the whole recipe on each. In the first repository it then adds the listener in `tests/wiring-fault/`, which gets a service of the wrong type, and expects `lint:container` in the `phpstan` check to report it. After that it copies the classes in `tests/kanon-breaches/` into a module and runs `arkitect` and `phpstan` again. The reported rule IDs per class must be exactly the expected set. The classes in `tests/kanon-breaches/Correct/` come close to a rule and are correct, so nothing may be reported on them. It needs Docker and about three minutes:

```
SYMFONY_TEMPLATE_GATES=1 python3 -m unittest tests.test_gates -v
```

`new-repo.py` re-sorts the `use` block of every PHP file after filling tokens, matching PHP CS Fixer's `ordered_imports` (alpha, class then function then const), because a namespace token changes the sort order per product. The comparison copies `OrderedImportsFixer::sortAlphabetically`.

## Refresh `composer.lock`

`template/composer.lock` is committed so a fresh clone installs the same versions. `new-repo.py` rewrites its `content-hash` for the new package name. After changing `template/composer.json`, run `composer update` in a generated repository and copy its `composer.lock` back.

## Refresh the Docker images and GitHub Actions

PHP is pinned to an exact release tag of serversideup/php, on both `FROM` lines in `template/Dockerfile`. Keep the version the same on both lines. A release tag is never rebuilt. The pin is there because the tag without a version can move to a new major version of the base image without a commit here. It also means security fixes arrive only when someone moves the tag here, and existing products move their own copy.

Traefik (`template/docker-compose.yml`) and Mailpit (`template/docker-compose.dev.yml`) are pinned to a minor version and get its patch releases on the next pull. `mysql:8.4` and `redis:8` follow their minor and major lines. `mysql:8.4` is named in `template/docker-compose.yml`, `template/docker-compose.factory.yml` and `template/.github/workflows/phpunit.yml`.

The five workflows in `template/.github/workflows/` pin `shivammathur/setup-php` to the commit of a release, with the version in a comment. Move the commit and the comment together in all five. `actions/checkout` and `actions/cache` follow their major version.

After moving an image tag, run the gate run and start the dev stack of a generated product. The gate run uses only the `development-cli` image and MySQL. This repository does not run the workflows.

## Rule copies

The files in `template/.ai/rules/` (except `index.md`) are copies of the Kanon references in [codysseydev/codyssey-skills](https://github.com/codysseydev/codyssey-skills) under `kanon/`, taken at one pinned commit. Each copy is a `paths:` header plus the source bytes. `template/scripts/rules-manifest.json` holds the pin in its `source.commit` key and lists every copy with its source path, globs and the sha256 of the source. The manifest keeps the `{{PRODUCT_NAMESPACE}}` token in its globs; `new-repo.py` fills it per product, the same way it fills the rule copies.

```
python3 template/scripts/sync-rules.py --check  # offline: exit 1 and list every rule copy and skill file that differs from the manifest
python3 template/scripts/sync-rules.py          # restore the copies from the pinned commit
```

There is one script. It finds its repository root as its own `scripts/..`, so it works on `template/` here and on the product root in a generated repository. Every product carries the same script and pin as `scripts/sync-rules.py` and `scripts/rules-manifest.json`. It checks and restores its copies with the two commands above, run from its root without the `template/` prefix, and picks up later Kanon changes by moving its own pin with `--update`.

A plain run and `--update` read git objects from the checkout named by `--skills <dir>` or `KANON_SKILLS_DIR`. Without one, the script shallow-fetches the commit into `.cache/codyssey-skills` (gitignored; `new-repo.py` never copies a `.cache` folder into a product). `--check` needs neither network nor git. Given a checkout, it also compares every rule copy and skill file with its source at the pinned commit.

`tests/test_rules_drift.py` runs `--check`, so the unit tests fail when a copy differs from the manifest. They need no network. They do not tell you that the pin is behind codyssey-skills main.

### Move the pin

1. Pick a codyssey-skills commit where `node kanon/kanon-compile/scripts/compile.mjs prove` passes, run in a checkout of that repository. Pin no other commit.
2. Run `python3 template/scripts/sync-rules.py --update --ref <sha>` with the full sha. Without `--ref` it takes the newest main, or the `HEAD` of the `--skills` checkout.
3. Review the rule and skill diff.
4. Run `python3 scripts/compile-kanon.py` and review the diff of `template/kanon-phparkitect.php`, `template/kanon-phpstan.neon` and `template/kanon-phpstan-rules.php`. A product's own `sync-rules.py --update` moves rules and skills but not these three files, which keep the template's version.
5. Commit the manifest, the copies and the three generated files together and open a pull request.

If a source file is missing at the new commit, `--update` reports it, changes nothing and exits 1.

### Move a product that still has `symfony.md`

codyssey-skills replaced `symfony.md` by twelve files, one per topic, so `--update` in a product generated before that change stops with `WARNING symfony.md: source ... not found`. In the product:

1. In `scripts/rules-manifest.json`, replace the `symfony.md` entry with the twelve `symfony-*.md` entries of `template/scripts/rules-manifest.json` in this repository. Replace `{{PRODUCT_NAMESPACE}}` in their globs with the product's namespace.
2. Delete `.ai/rules/symfony.md`.
3. In `.ai/rules/index.md`, replace the `symfony.md` row with the twelve rows of `template/.ai/rules/index.md`, with the same replacement.
4. Run `python3 scripts/sync-rules.py --update --ref <sha>` and then `python3 scripts/sync-rules.py --check`.

Verified Kanon checks for the Symfony stack that stay out, and why:

| Rule | Reason |
|---|---|
| SYM-003 | `ContainerAccessRules` already enforces it. |
| SYM-004 | Allows `Framework\` by class, so it reports `getenv()` there in an anonymous class, in a function file and in a trait that a module class uses. It also reports `$_SERVER['argv']` in a class in `tools/`. It can come back when the check allows the namespace. |
| SYM-015 | Reports `*ConsoleCommand` classes with `#[AsCommand]`, which `ClassShapeRules` holds to no shape. It also repeats the final and readonly rules for controllers, handlers, commands and queries. |
| SYM-016 (PHPArkitect) | Requires every message handler to be named `*CommandHandler` or `*QueryHandler`, event-bus handlers included, which no rule asks for. The PHPStan part of SYM-016 is on. |
| SYM-032 | Reports a controller with `#[AsController]`, which is valid, and repeats SYM-030. |
| SYM-057 | `ExceptionRules` already requires an HTTP status on domain exceptions. |
| SYM-052 | Reports valid ISO 8601 values in a `*Resource`: a month (`'Y-m'`), a time of day (`'H:i'`) and `\DATE_RFC3339_EXTENDED`. It can come back when the check accepts them. |
| SYM-067 | Reports `#[ORM\Entity(repositoryClass: ...)]`, which is valid. SYM-064 covers the `EntityManagerInterface` half. |
| SYM-058 | Reports every `*Handler` that uses `Security`, including a correct `LoginSuccessHandler implements AuthenticationSuccessHandlerInterface`. |
| SYM-023 (PHPArkitect part) | Final and readonly for events, which `ClassShapeRules` already enforces. The PHPStan part is on. |
| SYM-078 | Reports every `flush()` in a class with `#[AsEntityListener]`, including one in a method that Doctrine never calls, such as a `kernel.terminate` listener that stores what the entity listener collected. It can come back when the check reads the callback method only. |
| SYM-112, SYM-111, SYM-116, SYM-122 | Target test classes, which PHPArkitect and PHPStan exclude. |
| SYM-010, SYM-021, SYM-027, SYM-035, SYM-069, SYM-075, SYM-076, SYM-085, SYM-100, SYM-101, SYM-102, SYM-103, SYM-105, SYM-106, SYM-107 | Need parameters that name the product's own entities, SDK namespaces, modules or applications. |
| SYM-063 | Checked by Deptrac, which the template does not have. |
| PHP-012, PHP-016, PHP-018, PHP-022, PHP-030 | Catalog status `candidate`, so `kanon-compile` does not write them. |

SYM-080 reports a migration with an empty `down()`, also when it holds a comment: call `throwIrreversibleMigrationException()` with the reason instead. Not found, so a review still has to look for it: a `down()` that holds only `return;`, a migration without a `down()` (Doctrine's own `down()` aborts), and `throwIrreversibleMigrationException()` without a reason.

SYM-020 matches an interface of `symfony/mailer`. The template does not require the mailer, so the gate test declares a stand-in interface with that name.

SYM-011 reports a class whose namespace contains a folder or module named `Controller`, `Request`, `Resource`, `Enum`, `Event`, `Entity`, `Repository`, `Message` or `Dto`. That covers `Orders\Event\Venue` and a module called `Event`. Rename the folder or module (`Orders\Venues\Venue`), or keep the class in the slice folder.

Adding a rule copy means adding a manifest entry (`file`, `source`, `paths`), running `--update --ref <the pinned sha>` and adding a row to `template/.ai/rules/index.md`.

Each upstream reference starts with a generated-header comment that names the Kanon source repository. `test_8_no_private_leftovers` strips that line from the `.ai/rules/` copies before it searches for private names. It also allows the source URL and cache path in `sync-rules.py` and the `repository` value in the manifest.

A product records its own rule decisions in `.ai/rules/local-*.md`. The check does not report those files as stray and the sync never modifies or deletes them. An edited synced copy shows as drift.

### Skill folders

The same script and pin also write the Kanon skill folders into `.claude/skills/`. `skills.stack` in the manifest names a stack in `playbooks/scripts/stack-sets.json` of the source repository. The script reads that file at the pinned commit and copies the folders of the stack, `symfony` here: the folders of the stack it extends, then its skills, then its siblings, from `kanon/<name>/` to `.claude/skills/<name>/`, byte for byte. Test files (`*.test.mjs`) and `tests/` and `fixtures/` folders are left out. Today that is `symfony-kanon`, `kanon-pr-audit`, `core-kanon` and `php-kanon`.

`skills.files` in the manifest lists each copied file with its sha256. Only `--update` writes it. It is a lock that lets the offline `--check` name a drifted file, not a list of skill names to keep by hand. `--check` also reports a file inside one of those four folders that the manifest does not list. Other folders in `.claude/skills/` (the product's own skills and the template's) are never read, reported or touched.

`--update` removes a file that left the set when its bytes still match the old lock, and reports one that was edited and leaves it. An unlisted file is never deleted. A manifest without `skills` syncs rules only. An unknown stack, a missing `stack-sets.json` or a skill folder with no files left is reported and `--update` writes nothing.

## Factory recipe for this repository

`.factory/recipe.yml` runs the template's own checks: `unit`, `drift` and `gates`. The teardown removes the three Compose projects of the gate run in case a run was killed. `.factory/playbook.md` is the project file the factory reads.

## License

This repository is under the [MIT license](LICENSE). The license applies from the commit that adds it, and earlier versions of the Docker files in the history are not covered by it.

Third-party material and its notices are listed in `template/THIRD_PARTY_NOTICES.md`, which every product gets. The Kanon rule copies in `template/.ai/rules/` and the Kanon skill folders in `template/.claude/skills/` come from [codysseydev/codyssey-skills](https://github.com/codysseydev/codyssey-skills), which has the same license and copyright holder.

A repository made with `new-repo.py` gets no `LICENSE` file. It inherits `"license": "proprietary"` in `composer.json`, and its owner chooses the license.
