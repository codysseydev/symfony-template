<?php

declare(strict_types=1);

namespace Framework\Bus\Tests;

use Framework\Bus\CommandBus;
use Framework\Bus\EventBus;
use Framework\Bus\QueryBus;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase;
use Symfony\Component\Messenger\Exception\DelayedMessageHandlingException;
use Symfony\Component\Messenger\Handler\HandlersLocator;
use Symfony\Component\Messenger\MessageBus;
use Symfony\Component\Messenger\Middleware\DispatchAfterCurrentBusMiddleware;
use Symfony\Component\Messenger\Middleware\HandleMessageMiddleware;

final class BusTest extends TestCase
{
    #[Test]
    public function theQueryBusReturnsWhatTheHandlerReturns(): void
    {
        $bus = new QueryBus(new MessageBus([new HandleMessageMiddleware(new HandlersLocator([
            \stdClass::class => [static fn(\stdClass $query): string => 'answer'],
        ]))]));

        self::assertSame('answer', $bus->ask(new \stdClass()));
    }

    #[Test]
    public function theCommandBusRunsTheHandler(): void
    {
        $ran = false;
        $bus = new CommandBus(new MessageBus([new HandleMessageMiddleware(new HandlersLocator([
            \stdClass::class => [static function (\stdClass $command) use (&$ran): void {
                $ran = true;
            }],
        ]))]));

        $bus->dispatch(new \stdClass());

        self::assertTrue($ran);
    }

    #[Test]
    public function theCommandBusRethrowsTheHandlerExceptionUnwrapped(): void
    {
        $bus = new CommandBus(new MessageBus([new HandleMessageMiddleware(new HandlersLocator([
            \stdClass::class => [static function (\stdClass $command): never {
                throw new \DomainException('rejected');
            }],
        ]))]));

        $this->expectException(\DomainException::class);
        $this->expectExceptionMessage('rejected');

        $bus->dispatch(new \stdClass());
    }

    #[Test]
    public function theEventBusRunsTheListenersAtOnceWhenNoBusIsRunning(): void
    {
        $ran = false;
        [, $eventBus] = $this->commandAndEventBus(
            handler: static fn(\stdClass $command): null => null,
            listener: static function (\ArrayObject $event) use (&$ran): void {
                $ran = true;
            },
        );

        $eventBus->dispatch(new \ArrayObject());

        self::assertTrue($ran);
    }

    #[Test]
    public function theEventBusRethrowsTheListenerExceptionUnwrappedWhenNoBusIsRunning(): void
    {
        [, $eventBus] = $this->commandAndEventBus(
            handler: static fn(\stdClass $command): null => null,
            listener: static fn(\ArrayObject $event): never => throw new \DomainException('rejected'),
        );

        $this->expectException(\DomainException::class);
        $this->expectExceptionMessage('rejected');

        $eventBus->dispatch(new \ArrayObject());
    }

    #[Test]
    public function noListenerRunsWhenTheHandlerThrowsAfterDispatchingAnEvent(): void
    {
        $ran = false;
        [$commandBus] = $this->commandAndEventBus(
            handler: static function (\stdClass $command, EventBus $eventBus): never {
                $eventBus->dispatch(new \ArrayObject());

                throw new \DomainException('rejected');
            },
            listener: static function (\ArrayObject $event) use (&$ran): void {
                $ran = true;
            },
        );

        try {
            $commandBus->dispatch(new \stdClass());
            self::fail('The handler exception did not reach the caller.');
        } catch (\DomainException) {
            self::assertFalse($ran);
        }
    }

    #[Test]
    public function aListenerExceptionStaysWrappedOnceTheCommandHasFinished(): void
    {
        $rejected = new \DomainException('rejected');
        [$commandBus] = $this->commandAndEventBus(
            handler: static function (\stdClass $command, EventBus $eventBus): void {
                $eventBus->dispatch(new \ArrayObject());
            },
            listener: static fn(\ArrayObject $event): never => throw $rejected,
        );

        try {
            $commandBus->dispatch(new \stdClass());
            self::fail('The listener exception did not reach the caller.');
        } catch (DelayedMessageHandlingException $delayedMessageHandlingException) {
            self::assertSame([$rejected], array_values($delayedMessageHandlingException->getWrappedExceptions(recursive: true)));
        }
    }

    /**
     * The two buses share one DispatchAfterCurrentBusMiddleware, as they do in the
     * container. That is how the event bus knows a command is still running.
     *
     * @return array{CommandBus, EventBus}
     */
    private function commandAndEventBus(\Closure $handler, \Closure $listener): array
    {
        $afterCurrentBus = new DispatchAfterCurrentBusMiddleware();

        $eventBus = new EventBus(new MessageBus([$afterCurrentBus, new HandleMessageMiddleware(new HandlersLocator([
            \ArrayObject::class => [$listener],
        ]))]));

        $commandBus = new CommandBus(new MessageBus([$afterCurrentBus, new HandleMessageMiddleware(new HandlersLocator([
            \stdClass::class => [static fn(\stdClass $command): mixed => $handler($command, $eventBus)],
        ]))]));

        return [$commandBus, $eventBus];
    }
}
