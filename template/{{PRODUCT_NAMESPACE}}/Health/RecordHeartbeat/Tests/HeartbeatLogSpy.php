<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Tests;

use Doctrine\DBAL\Connection;
use Psr\Log\AbstractLogger;

/**
 * Stands in for the listener's logger. Each time the listener writes a line, it
 * also notes which heartbeats another database connection can read at that moment.
 */
final class HeartbeatLogSpy extends AbstractLogger
{
    /**
     * @var list<array<mixed>>
     */
    public array $lines = [];

    /**
     * @var list<list<mixed>>
     */
    public array $committedProcessNames = [];

    public function __construct(private readonly Connection $secondConnection) {}

    #[\Override]
    public function log(mixed $level, string|\Stringable $message, array $context = []): void
    {
        $this->lines[] = $context;
        $this->committedProcessNames[] = $this->secondConnection->fetchFirstColumn('select process_name from health_heartbeats');
    }
}
