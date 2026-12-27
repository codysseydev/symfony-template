---
name: preflight
description: >-
  Run the {{PRODUCT_NAME}} pre-PR verification chain: every gate in
  .factory/recipe.yml in order, stopping at the first failure, then the Kanon
  PR audit of the branch diff. Use when the user says "preflight", "run the
  checks", "verify before pushing", "is this ready for a PR", or before opening or
  updating a pull request. Not for reviewing someone else's PR.
---

# Preflight verification chain

The gates are the checks in `.factory/recipe.yml`. Read the recipe, then run each
check in the order it lists them, in Docker as the recipe says. Do not copy the
commands from memory; the recipe is the single source and it changes.

## Run order

1. Read `.factory/recipe.yml` and list the checks in order.
2. Run the setup steps once if the stack is not up yet (build, services, install,
   env, migrate).
3. Run the first check. If it fails, stop. Report the failure with its output,
   propose the fix, and continue only once that check passes. A later gate passing
   means nothing while an earlier one fails.
4. Repeat for each check until all pass.

Notes that hold for any recipe:

- The coding-standard check only reports (`--dry-run`). If it fails, run
  `vendor/bin/php-cs-fixer fix` in the container, re-run the check, and mention
  the files it changed so they get committed.
- An architecture check enforces module isolation, class shape, exceptions and
  container access. Never fix a failure by adding to the baseline file; fix the
  code.
- The static analysis check runs at level max with zero errors. Keep it there. Add
  no new ignore annotation without a stated reason. It reads the compiled dev
  container, so `composer phpstan` warms the cache first. Then it runs
  `lint:container`, which fails when a service is passed where another type is
  expected. It does not find a scalar of the wrong type, a service registered only
  for `prod`, or a service that nothing uses.
- Rector runs with `--dry-run`. If it reports a change, apply it with
  `vendor/bin/rector process`, then re-run the coding-standard check, because the
  two must agree.
- The test check runs the three suites: Modules, Framework and Architecture. It
  needs MySQL, which the recipe starts.

## Rule audit

Run this once every gate has passed. The gates run in Docker; the audit script does
not, so check `node` on the host first (`node --version`). If `node` is missing or
older than 20, stop and say that `/preflight` needs Node 20 or newer on this machine
to run `kanon-pr-audit/scripts/findings.mjs`.

Then run `/kanon-pr-audit` on the branch diff. Report each finding with its rule ID,
file and line.

## Final report

One line per gate: PASS or FAIL plus the relevant number (files fixed, violations,
errors, tests passed). One line for the audit: the number of high, med and low
findings.

Then a verdict: ready to push, or what must change first. A high finding (a broken
MUST or MUST NOT) goes under what must change first. List med and low findings; they
do not block.
