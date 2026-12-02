# Project Rules Index

Before planning or editing, find the row whose globs match the file's path and read that rule file. Each rule file is a copy of a Kanon reference with a `paths:` header added, kept in line with the Kanon source repository by this repository's own `scripts/sync-rules.py`. Edit a rule here only to record a decision the product made on purpose. An edited synced copy shows as drift and the next sync overwrites it, so put product decisions in a file named `local-<topic>.md` in this folder. The sync and the check never touch `local-` files.

To update the copies, run `python3 scripts/sync-rules.py`. To see drift without writing anything, run `python3 scripts/sync-rules.py --check`, which exits 1 on drift. Without network access, point the script at a checkout of the Kanon source repository with `--skills <dir>` or the `KANON_SKILLS_DIR` environment variable.

`symfony.md` is an early overlay with a short rule set. It grows as the Kanon Symfony overlay does, and the template resyncs it with the script then.

| Applies to | Rule file | Governs |
| --- | --- | --- |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, tools/** | .ai/rules/php-core.md | Every production PHP class, whatever the framework |
| {{PRODUCT_NAMESPACE}}/** | .ai/rules/reliability.md | Batch imports, bulk jobs and other code that processes many independent records |
| {{PRODUCT_NAMESPACE}}/**, Framework/**, config/** | .ai/rules/symfony.md | Symfony controllers, services, Messenger message handlers, console commands |
