<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

use Doctrine\Bundle\DoctrineBundle\Attribute\AsEntityListener;
use Doctrine\ORM\Events;

#[AsEntityListener(event: Events::postUpdate, entity: CountingEntity::class)]
final readonly class CountingEntityListener
{
    public function __construct(private ChangeBuffer $buffer) {}

    public function __invoke(CountingEntity $entity): void
    {
        $this->buffer->add($entity->changes);
        $this->buffer->flush();
    }
}
