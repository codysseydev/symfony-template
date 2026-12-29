<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
#[ORM\Table(name: 'health_counting')]
#[ORM\HasLifecycleCallbacks]
final class CountingEntity
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    #[ORM\Column]
    public int $changes = 0;

    #[ORM\PrePersist]
    #[ORM\PreUpdate]
    public function count(): void
    {
        ++$this->changes;
    }
}
