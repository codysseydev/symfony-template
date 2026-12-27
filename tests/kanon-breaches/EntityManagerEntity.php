<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\EntityManagerInterface;
use Doctrine\ORM\Mapping as ORM;

#[ORM\Entity]
#[ORM\Table(name: 'health_em_entity')]
final class EntityManagerEntity
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    public function save(EntityManagerInterface $entityManager): void
    {
        $entityManager->persist($this);
    }
}
