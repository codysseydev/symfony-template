<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

use Doctrine\ORM\EntityManagerInterface;

final readonly class DoctrineHeartbeatRepository implements HeartbeatRepository
{
    public function __construct(private EntityManagerInterface $entityManager) {}

    /**
     * Only persists: the `doctrine_transaction` middleware on `command.bus` flushes.
     */
    public function add(Heartbeat $heartbeat): void
    {
        $this->entityManager->persist($heartbeat);
    }
}
