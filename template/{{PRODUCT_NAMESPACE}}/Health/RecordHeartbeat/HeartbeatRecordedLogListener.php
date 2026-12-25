<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

use Psr\Log\LoggerInterface;
use Symfony\Component\Messenger\Attribute\AsMessageHandler;

/**
 * In prod Symfony's built-in logger writes errors only, so this line appears there
 * once the product configures a logger.
 */
#[AsMessageHandler(bus: 'event.bus')]
final readonly class HeartbeatRecordedLogListener
{
    public function __construct(private LoggerInterface $logger) {}

    public function __invoke(HeartbeatRecordedEvent $event): void
    {
        $this->logger->info('Heartbeat {heartbeat_id} recorded for {process_name}, reported at {reported_at}.', [
            'heartbeat_id' => $event->heartbeatId,
            'process_name' => $event->processName,
            'reported_at' => $event->reportedAt->format(\DATE_ATOM),
        ]);
    }
}
