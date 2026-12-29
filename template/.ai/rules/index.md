# Project Rules Index

Before planning or editing, find the row whose globs match the file's path and read that rule file. Each rule file is a copy of a Kanon reference with a `paths:` header added, kept in line with the Kanon source repository by this repository's own `scripts/sync-rules.py`. Edit a rule here only to record a decision the product made on purpose. An edited synced copy shows as drift and the next sync overwrites it, so put product decisions in a file named `local-<topic>.md` in this folder. The sync and the check never touch `local-` files.

The copies are pinned to one commit of the Kanon source repository. `scripts/rules-manifest.json` records that commit in `source.commit`, and for each copy its source path, its globs and the sha256 of the source.

- `python3 scripts/sync-rules.py --check` compares each copy with the manifest and exits 1 on drift or on a file the manifest does not list. It needs no network.
- `python3 scripts/sync-rules.py` restores the copies from the pinned commit. It fetches that commit, so it needs network unless `.cache/` already has it or you give a checkout of the Kanon source repository with `--skills <dir>` or the `KANON_SKILLS_DIR` environment variable.
- `python3 scripts/sync-rules.py --update` moves the pin to the newest main and rewrites the copies and the manifest. Add `--ref <sha>` (the full sha) to pick the commit. Review the rule diff and commit the manifest and the copies together.

The same script and pin also copy the Kanon skill folders into `.claude/skills/` (`symfony-kanon`, `kanon-pr-audit`, `core-kanon`, `php-kanon`). `--check` reports a drifted or stray file there, and other skill folders are left alone.

`kanon-phparkitect.php`, `kanon-phpstan.neon` and `kanon-phpstan-rules.php` at the repository root are compiled from the commit the template was pinned to when this repository was generated. Moving the pin with `sync-rules.py --update` does not regenerate them, and a product that already exists does not get new checks from a newer template. Do not edit them.

| Applies to | Rule file | Governs |
| --- | --- | --- |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, tools/** | .ai/rules/php-core.md | Every production PHP class, whatever the framework |
| {{PRODUCT_NAMESPACE}}/** | .ai/rules/reliability.md | Batch imports, bulk jobs and other code that processes many independent records |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-authorization.md | Voters, access checks, the current user, `config/packages/security.*` |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-console.md | Console commands, schedules, workers, message routing, retries, the failure transport |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-controllers.md | Symfony controllers and their route attributes |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-di.md | Services and their wiring, `config/services.*`, `config/packages/`, cache keys |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-domain.md | Entities, value objects, read models, domain services, domain exceptions |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-http-api.md | Route files, request and response DTOs, statuses, response shape, webhooks, rate limits, exceptions as responses |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-integrations.md | Gateways, HTTP clients, notifications, outside services |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-isolation.md | Module folders and namespaces, imports and associations between modules, application surfaces |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-messenger.md | Commands, queries, events, their handlers and listeners, the Messenger buses, the folder of a slice |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-performance.md | Doctrine queries, repositories, query handlers, reports, fetch modes |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-persistence.md | Repositories, Doctrine mapping, queries, migrations, ids |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony-testing.md | Tests, their factories and test doubles, and a change of behavior that ships without one |
