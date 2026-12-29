<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\Bundle\DoctrineBundle\Attribute\AsEntityListener;
use Doctrine\ORM\Event\PostUpdateEventArgs;
use Doctrine\ORM\Events;

#[AsEntityListener(event: Events::postUpdate, entity: FlushingEntity::class)]
final readonly class FlushingEntityListener
{
    public function __invoke(FlushingEntity $entity, PostUpdateEventArgs $args): void
    {
        ++$entity->changes;
        $args->getObjectManager()->flush();
    }
}
