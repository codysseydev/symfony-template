<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\Event\PostPersistEventArgs;
use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
#[ORM\Table(name: 'health_flushing')]
#[ORM\HasLifecycleCallbacks]
final class FlushingEntity
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    #[ORM\Column]
    public int $changes = 0;

    #[ORM\PostPersist]
    public function count(PostPersistEventArgs $args): void
    {
        ++$this->changes;
        $args->getObjectManager()->flush();
    }
}
