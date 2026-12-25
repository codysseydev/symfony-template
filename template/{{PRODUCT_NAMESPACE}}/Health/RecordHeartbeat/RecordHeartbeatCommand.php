<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

use Symfony\Component\Validator\Constraints as Assert;

/**
 * No *Request validates this command, so it carries the constraints itself and the
 * `validation` middleware on `command.bus` checks them.
 */
final readonly class RecordHeartbeatCommand
{
    public function __construct(
        #[Assert\NotBlank]
        #[Assert\Uuid(versions: [Assert\Uuid::V7_MONOTONIC])]
        public string $heartbeatId,
        #[Assert\NotBlank]
        #[Assert\Length(max: Heartbeat::PROCESS_NAME_MAX_LENGTH)]
        public string $processName,
        public \DateTimeImmutable $reportedAt,
    ) {}
}
