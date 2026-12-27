<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\WiringFault;

use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedEvent;
use Psr\Log\LoggerInterface;
use Symfony\Component\DependencyInjection\Attribute\Autowire;
use Symfony\Component\Messenger\Attribute\AsMessageHandler;

/** The container compiles, but gives this listener a message bus where it asks for a logger. */
#[AsMessageHandler(bus: 'event.bus')]
final readonly class MiswiredListener
{
    public function __construct(#[Autowire(service: 'query.bus')] private LoggerInterface $logger) {}

    public function __invoke(HeartbeatRecordedEvent $event): void
    {
        $this->logger->info($event->heartbeatId);
    }
}
