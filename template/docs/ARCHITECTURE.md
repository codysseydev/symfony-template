# {{PRODUCT_NAME}} Architecture

{{PRODUCT_PITCH}}

The product's decisions, glossary, brief and event model live in the `{{PRODUCT_SLUG}}-docs` brain vault. This file covers only how the code is laid out.

## Layout

```
{{PRODUCT_NAMESPACE}}/
  <Module>/          one bounded context per module
Framework/           shared infrastructure: the Kernel, the buses, the schedule, the CORS origin env processor, the failure table migration, no product rules
config/              bundle config and the glue that reads modules.php
tests/Architecture/  architecture tests (module isolation, class shape, console command naming, exceptions, container access, and the configuration rules in ConfigurationTest and RouteTest)
tools/phpstan/       PHPStan extensions
```

There is no `src/` folder. A module's namespace is `{{PRODUCT_NAMESPACE}}\<Module>` and mirrors its directory path. Migrations live in each module. The one exception is the Messenger failure table in `Framework/Migrations/`.

## Modules

A module is a bounded context. It owns its entities, migrations, slices and tests. Another module reaches it only through contracts and domain events, never through its classes, relations or tables (`.ai/rules/`).

`modules.php` is the one list of modules. The service config, the route config, the Doctrine mapping, the migrations config, PHPArkitect, PHPStan, Rector and PHP CS Fixer all read it. Add a module with `/new-module`.

A module has four fixed parts:

```
{{PRODUCT_NAMESPACE}}/<Module>/
  <module>-services.php   ContainerConfigurator closure, imported by config/services.php
  <module>-routes.php     RoutingConfigurator closure, imported by config/routes.php
  Migrations/             this module's Doctrine migrations
  <Action>/               one folder per slice
```

`config/routes.php` imports each module's route file with the prefix `/api`, so a `#[Route]` path does not repeat it: `#[Route('/health/status')]` answers at `/api/health/status`. `RouteTest` fails when a path repeats the prefix or a route lands outside it.

## Access

Every path under `/api` needs a login by default. `access_control` in `config/packages/security.php` lists the public paths first (`^/api/health/status$` with `PUBLIC_ACCESS`), and `^/api/` with `IS_AUTHENTICATED_FULLY` after them. The first match wins, so a new public path goes above `^/api/`. There is no authenticator yet, so a new endpoint answers 401 until the product adds a login or lists the path. `RouteTest` sends each POST, PUT, PATCH and DELETE route without a login and expects 401 or 403, except routes named in its `PUBLIC_ROUTES`.

## Slices

One action is one folder holding every piece it needs:

```
{{PRODUCT_NAMESPACE}}/<Module>/<Action>/
  <Action>Command.php          write slices; read slices use <Action>Query.php
  <Action>CommandHandler.php   orchestrates, holds no business logic
  <Action>Controller.php       single-action __invoke() with a #[Route]
  <Action>Request.php          input DTO read with #[MapRequestPayload]
  <Action>Resource.php         maps the result to an array for JsonResponse
  <Fact>Event.php              past-tense fact, only when state changes
  <Fact><Job>Listener.php      one job that follows the event, on event.bus
  Tests/                       tests and Foundry factories live beside the code
```

`Health/GetStatus` is the sample read slice and `Health/RecordHeartbeat` the sample write slice, with an entity, a repository, an event, a listener, a migration and tests. The write slice has no route.

Entities, enums and exceptions sit in the slice or entity concept folder that owns them, never in type folders such as `Entity/` or `Enums/`.

## Buses

There are three buses, each behind a class in `Framework\Bus`:

- `CommandBus::dispatch()` sends a command through `command.bus`, which validates the command's `#[Assert\...]` constraints and then runs the handler in a Doctrine transaction.
- `QueryBus::ask()` sends a query through `query.bus` and returns the handler's result.
- `EventBus::dispatch()` sends a domain event through `event.bus`, always with `DispatchAfterCurrentBusStamp`. The listeners run after the command's transaction has committed, and not at all when the command fails. An event may have no listener.

A handler or listener declares its bus with `#[AsMessageHandler(bus: 'command.bus')]`, `#[AsMessageHandler(bus: 'query.bus')]` or `#[AsMessageHandler(bus: 'event.bus')]`. Product classes depend on the three bus classes, never on `MessageBusInterface`.

A listener that throws cannot undo the command, because the command has already committed. The caller of `CommandBus::dispatch()` gets a `DelayedMessageHandlingException`. `event.bus` opens no transaction, so a listener that changes state dispatches a command.

## Failed messages

A message on the `async` transport that fails is tried three more times (`retry_strategy` on `async` in `config/packages/framework.php` holds the number of retries and the delay), or not at all when the handler throws an `UnrecoverableMessageHandlingException`. If it still fails, it goes to the `failed` transport (`failure_transport` in `config/packages/framework.php`), which is the MySQL table `messenger_messages`. The table comes from `Framework/Migrations/`, not from Messenger's automatic setup, so run the migrations before the worker starts.

```
php bin/console messenger:failed:show                             # list the failed messages with their ids
php bin/console messenger:failed:show <id> -vv                    # one message with its error and stack trace
php bin/console messenger:failed:retry <id> --force --redispatch  # send it back to async
php bin/console messenger:failed:remove <id>                      # delete it without handling it
```

Fix the cause before you retry. The `queue` container (`messenger:consume async`) must be running, because it handles the message. If the message fails again, it comes back to `failed` under a new id, any number of times.

Do not leave out `--redispatch`. Without it the command handles the message itself, and a failure can delete the message for good while the command still prints "All done!". That happens at once when the handler throws an `UnrecoverableMessageHandlingException`, and on the fourth failed retry for any other exception.

Do not run `messenger:consume failed` either, although the retry command suggests it. It deletes a message that keeps failing within seconds.

Only `async` uses the failure transport. A message that fails in the `scheduler` container is not kept, unless its class is routed to `async`.

## Tests

Tests run with PHPUnit. A test that touches the database carries Foundry's `#[ResetDatabase]`, which drops the database, recreates it and runs the migrations. In the test environment `_test` is added to the database name in `DATABASE_URL`, so your own database is never the one dropped. Each entity has a Foundry factory in the `Tests/` folder of its slice. Assert dispatched events with `InteractsWithMessenger` from `zenstruck/messenger-test`.

## Gates

The checks every change must pass are listed in `.factory/recipe.yml`, and they run in Docker. Run them with `/preflight`.

## Local development with a frontend

Run the frontend on `http://localhost:3000` and the API on `http://localhost:8000`. Both are on the site `localhost`, so `SameSite=Lax` cookies are sent and the frontend can read a host-only `XSRF-TOKEN` cookie. The template sets no session or CSRF cookie yet; this pairing is what cookie auth needs once a product adds it. `config/packages/nelmio_cors.php` allows the one origin in `FRONTEND_URL` (`.env.example`) on `/api/` with credentials. Set it to the frontend's exact origin. `Framework\Cors\FrontendOriginEnvProcessor` throws on `*`, a path or a trailing slash, and an empty value allows no origin. Open the browser at `localhost`, not `127.0.0.1`.

Traefik routes `{{PRODUCT_SLUG}}.test` and `localhost` to the app. The router is `symfony-{{PRODUCT_SLUG}}`, and the dev Traefik reads only containers labelled `product.slug={{PRODUCT_SLUG}}`. A Traefik without that constraint on the same Docker daemon also registers this router and can claim the `localhost` rule, and host port 8000 is published by one stack at a time.

The development ports of MySQL (`FORWARD_DB_PORT`, default 3306), Redis (`FORWARD_REDIS_PORT`, default 6379) and Mailpit (8025) are bound to `127.0.0.1` in `docker-compose.dev.yml`, so they answer only on the developer's own machine. Set only a port number in the two `FORWARD_*` variables, not an address. To open one on purpose, remove the `127.0.0.1:` prefix from its line in that file. The app on port 8000 is published on every interface and answers in the whole network for the hosts `{{PRODUCT_SLUG}}.test` and `localhost`, with detailed error pages on (`APP_ENV=dev` and `APP_DEBUG=1` in `.env.example`).
