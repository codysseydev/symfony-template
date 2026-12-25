<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\Bundle\DoctrineBundle\Repository\ServiceEntityRepository;
use Doctrine\Persistence\ManagerRegistry;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;

/**
 * @extends ServiceEntityRepository<Heartbeat>
 */
final class LookupHeartbeatRepository extends ServiceEntityRepository
{
    public function __construct(ManagerRegistry $registry)
    {
        parent::__construct($registry, Heartbeat::class);
    }
}
