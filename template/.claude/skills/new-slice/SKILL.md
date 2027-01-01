---
name: new-slice
description: >-
  Add a new feature endpoint (vertical slice) inside an existing {{PRODUCT_NAME}}
  module: the command or query, handler, controller, request, resource, event,
  and tests for one action. Controller files are skipped for slices dispatched
  from a console command, a schedule or a message handler. Not for creating a
  brand-new module (see new-module).
---

# Creating a New Vertical Slice

You are adding one action to an existing module. Follow every rule below. The
rules are in `.ai/rules/`; read the files that match the paths you will touch
before writing (`.ai/rules/index.md` lists them).

## Pre-flight

0. If the slice adds an aggregate, a cross-module interaction, or a term missing
   from the glossary in the `{{PRODUCT_SLUG}}-docs` brain vault, run
   `/domain-design` first. Otherwise proceed.
1. Read `docs/ARCHITECTURE.md` and the module's existing slices.
2. Identify the module that owns the capability. If the slice needs another
   module's classes to do its job, it is in the wrong place or the collaboration
   must become a contract or an event.
3. If the module has more than ten action folders, pick the domain concern
   group (for example `Lifecycle/`, `Queries/`, `Management/`).

## File placement

- Group files by what they belong to. An entity, its enum, its repository and its
  exceptions sit in the slice that owns them, or in an entity concept folder such
  as `{{PRODUCT_NAMESPACE}}/Billing/Subscription/` when several slices share them.
- Never create type folders: no `Enums/`, `Events/`, `Listeners/`, `Exceptions/`,
  `Entity/`, `Contracts/`.
- The module's `<module>-services.php`, `<module>-routes.php`, `Migrations/` and
  base exception stay at the module root.

## Slice structure (write operation)

```
{{PRODUCT_NAMESPACE}}/<Module>/<Action>/
  <Action>Command.php          final readonly, promoted props
  <Action>CommandHandler.php   final readonly, orchestrator only
  <Action>Controller.php       final readonly, single-action __invoke()
  <Action>Request.php          final readonly input DTO with validation attributes
  <Action>Resource.php         final readonly, maps the result to an array
  <Fact>Event.php              final readonly, past tense, for example OrderPlacedEvent
  <Fact><Job>Listener.php      final readonly, one job, for example OrderPlacedMailListener
  Tests/
    <Action>Test.php
    <Entity>Factory.php        Foundry factory, one per entity
```

For a read operation, replace Command and CommandHandler with Query and
QueryHandler. The query handler returns a result DTO such as `OrderSummary`.

## Slices with no HTTP surface

Skip the controller, request, resource and route when no route reaches the
command, for example when a console command, a schedule or another handler
dispatches it.

- Create: Command, CommandHandler, an Event when state changes, an exception only
  when the caller must tell a failure apart, and a handler test. Put
  `#[Assert\...]` constraints on the command: no request validates it, so the
  `validation` middleware on `command.bus` does.
- Test: `Tests/<Action>CommandHandlerTest.php` dispatches the command through
  `CommandBus` and asserts the state change and the event. Calling the handler
  directly writes nothing, because the bus flushes and commits. There is no
  controller test because there is no endpoint.
- Sample: `{{PRODUCT_NAMESPACE}}/Health/RecordHeartbeat/`.
- A console command is a separate class named `<Action>ConsoleCommand` with
  `#[AsCommand]` and an `__invoke()` method. It dispatches the command through
  `CommandBus`.

## Orchestrator pattern

Application-layer classes coordinate, they do not execute. A controller reads the
request, dispatches a command or asks a query, and returns a resource. A handler
resolves dependencies, calls entity methods and dispatches events. Business rules
and state transitions live on the entity. A handler never updates entity state
directly, creates related records inline, or calls an external service directly.

## Tell, don't ask

Push the decision into the object. Write `$subscription->recoverIfPastDue()` on the
entity, not `if ($sub->isPastDue()) { $sub->activate(); }` in the handler.

## Wiring

The module's `<module>-services.php` loads every class in the module folder as an
autowired, autoconfigured service, and `<module>-routes.php` imports the
`#[Route]` attributes of the controllers. A new slice needs no registration.

- A handler declares its bus: `#[AsMessageHandler(bus: 'command.bus')]` for a
  command, `#[AsMessageHandler(bus: 'query.bus')]` for a query. It has one handler
  per message and an `__invoke()` method.
- A command handler dispatches its event through `Framework\Bus\EventBus`, after the
  state change. The bus holds the event until the transaction has committed.
- A listener declares `#[AsMessageHandler(bus: 'event.bus')]` and does one job. An
  event may have any number of listeners, or none. A listener that changes state
  dispatches a command through `CommandBus`; `event.bus` opens no transaction.
- A `#[Route]` path is relative to `/api`, which `config/routes.php` sets for all
  modules. Do not write `/api` in it. A new endpoint answers 401 until the product
  has a login or its path gets a `PUBLIC_ACCESS` entry above `^/api/` in
  `config/packages/security.php`. A POST, PUT, PATCH or DELETE route that is public
  on purpose also goes into `PUBLIC_ROUTES` in `tests/Architecture/RouteTest.php`.
- Product classes depend on `Framework\Bus\CommandBus`, `Framework\Bus\QueryBus` or
  `Framework\Bus\EventBus`, never on `MessageBusInterface` or the container.
- An entity gets a repository interface and a `Doctrine<Entity>Repository` whose
  `add()` only calls `persist()`. Exception: when the entity has a unique index
  on a business value such as an email, `add()` also flushes and turns the
  duplicate-key violation into a domain exception (SYM-083, PHP-059). The
  interface is autowired to its one implementation.
- `QueryBus::ask()` is typed by `tools/phpstan/QueryBusReturnTypeExtension.php`: it
  resolves `<Query>Handler::__invoke()`, so name the handler after the query.

## Example

```php
<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Orders\PlaceOrder;

use Framework\Bus\CommandBus;
use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\HttpKernel\Attribute\MapRequestPayload;
use Symfony\Component\Routing\Attribute\Route;

final readonly class PlaceOrderController
{
    public function __construct(private CommandBus $commandBus) {}

    #[Route('/orders', name: 'orders.order.place', methods: ['POST'])]
    public function __invoke(#[MapRequestPayload] PlaceOrderRequest $request): JsonResponse
    {
        $this->commandBus->dispatch(new PlaceOrderCommand($request->customerId));

        return new JsonResponse(status: Response::HTTP_ACCEPTED);
    }
}
```

Commands, queries and events are `final readonly` with promoted public properties
and carry ids and scalars only. Use `declare(strict_types=1)` in every file.

## After creating the slice

1. Write tests following the rules: happy path, failure paths, edge cases, and a
   request-level assertion for every rendered HTTP status. Functional tests extend
   `WebTestCase`.
2. Put `#[ResetDatabase]` (`Zenstruck\Foundry\Attribute\ResetDatabase`) on every
   test class that touches the database. Create rows with the entity's Foundry
   factory. Clear the entity manager before you read a row back.
3. If the handler dispatches an event, use `InteractsWithMessenger` and assert the
   event's class and properties:
   `$this->bus('event.bus')->dispatched()->messages(OrderPlacedEvent::class)`.
4. If the slice adds a Doctrine entity, put it in the slice folder with
   `#[ORM\Entity]` and add a migration with a `down()` to the module's
   `Migrations/` folder. The test database is built from the migrations, so a
   missing one fails the tests.
5. Run `/preflight`.
