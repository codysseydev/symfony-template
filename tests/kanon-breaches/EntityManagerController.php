<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\EntityManagerInterface;

final class EntityManagerController
{
    public function __invoke(EntityManagerInterface $entityManager): void
    {
        $entityManager->flush();
    }
}
