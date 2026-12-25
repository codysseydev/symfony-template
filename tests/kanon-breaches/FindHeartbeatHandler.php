<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\EntityManagerInterface;
use Doctrine\ORM\EntityRepository;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;

final readonly class FindHeartbeatHandler
{
    public function __invoke(EntityManagerInterface $entityManager): ?Heartbeat
    {
        return $entityManager->getRepository(Heartbeat::class)->find('heartbeat-1');
    }

    /**
     * @param EntityRepository<Heartbeat> $heartbeats
     */
    public function fromRepository(EntityRepository $heartbeats): ?Heartbeat
    {
        return $heartbeats->find('heartbeat-1');
    }
}
