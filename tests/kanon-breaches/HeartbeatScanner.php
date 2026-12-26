<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\EntityManagerInterface;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;

final class HeartbeatScanner
{
    public function count(EntityManagerInterface $entityManager): int
    {
        return \count($entityManager->getRepository(Heartbeat::class)->findAll());
    }
}
