# {{PRODUCT_NAME}} Architecture

{{PRODUCT_PITCH}}

The product's decisions, glossary, brief and event model live in the `{{PRODUCT_SLUG}}-docs` brain vault. This file covers only how the code is laid out.

## Layout

```
{{PRODUCT_NAMESPACE}}/
  <Module>/          one bounded context per module
Framework/           shared infrastructure: the Kernel, the buses, the schedule, no product rules
config/              bundle config and the glue that reads modules.php
tests/Architecture/  architecture tests (module isolation, class shape, console command naming, exceptions, container access)
tools/phpstan/       PHPStan extensions
```

There is no `src/` folder. A module's namespace is `{{PRODUCT_NAMESPACE}}\<Module>` and mirrors its directory path. Migrations live in each module.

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

## Tests

Tests run with PHPUnit. A test that touches the database carries Foundry's `#[ResetDatabase]`, which drops the database, recreates it and runs the migrations. In the test environment `_test` is added to the database name in `DATABASE_URL`, so your own database is never the one dropped. Each entity has a Foundry factory in the `Tests/` folder of its slice. Assert dispatched events with `InteractsWithMessenger` from `zenstruck/messenger-test`.

## Gates

The checks every change must pass are listed in `.factory/recipe.yml`, and they run in Docker. Run them with `/preflight`.
