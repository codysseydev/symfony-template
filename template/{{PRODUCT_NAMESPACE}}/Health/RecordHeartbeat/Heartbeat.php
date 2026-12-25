<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

use Doctrine\ORM\Mapping as ORM;

/**
 * One report from a background process that it was alive at a given time.
 */
#[ORM\Entity]
#[ORM\Table(name: 'health_heartbeats')]
final class Heartbeat
{
    public const int PROCESS_NAME_MAX_LENGTH = 100;

    private function __construct(
        #[ORM\Id]
        #[ORM\Column(length: 36)]
        public readonly string $id,
        #[ORM\Column(length: self::PROCESS_NAME_MAX_LENGTH)]
        public readonly string $processName,
        #[ORM\Column]
        public readonly \DateTimeImmutable $reportedAt,
    ) {}

    public static function record(string $id, string $processName, \DateTimeImmutable $reportedAt): self
    {
        return new self($id, $processName, $reportedAt);
    }
}
