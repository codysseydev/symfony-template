<?php

declare(strict_types=1);

namespace Framework\Bus;

use Symfony\Component\DependencyInjection\Attribute\Autowire;
use Symfony\Component\Messenger\Exception\HandlerFailedException;
use Symfony\Component\Messenger\MessageBusInterface;
use Symfony\Component\Messenger\Stamp\DispatchAfterCurrentBusStamp;

/**
 * Sends a domain event through `event.bus`, always with DispatchAfterCurrentBusStamp.
 * Called from a command handler, the listeners run after the command's transaction
 * has committed, and not at all if the command fails. Called when no bus is
 * running, they run at once, and a listener that throws has its exception rethrown
 * as it was, not wrapped in HandlerFailedException.
 */
final readonly class EventBus
{
    public function __construct(
        #[Autowire(service: 'event.bus')]
        private MessageBusInterface $eventBus,
    ) {}

    public function dispatch(object $event): void
    {
        try {
            $this->eventBus->dispatch($event, [new DispatchAfterCurrentBusStamp()]);
        } catch (HandlerFailedException $handlerFailedException) {
            throw array_values($handlerFailedException->getWrappedExceptions())[0] ?? $handlerFailedException;
        }
    }
}
