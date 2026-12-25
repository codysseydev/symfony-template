<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

final readonly class HeartbeatRecordedEvent
{
    public function __construct(
        public string $heartbeatId,
        public string $processName,
        public \DateTimeImmutable $reportedAt,
    ) {}
}
