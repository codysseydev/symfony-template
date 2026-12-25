<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

use Framework\Bus\EventBus;
use Symfony\Component\Messenger\Attribute\AsMessageHandler;

#[AsMessageHandler(bus: 'command.bus')]
final readonly class RecordHeartbeatCommandHandler
{
    public function __construct(
        private HeartbeatRepository $heartbeats,
        private EventBus $eventBus,
    ) {}

    public function __invoke(RecordHeartbeatCommand $command): void
    {
        $this->heartbeats->add(Heartbeat::record(
            $command->heartbeatId,
            $command->processName,
            $command->reportedAt,
        ));

        $this->eventBus->dispatch(new HeartbeatRecordedEvent(
            $command->heartbeatId,
            $command->processName,
            $command->reportedAt,
        ));
    }
}
