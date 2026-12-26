<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\ORM\Mapping as ORM;
use Symfony\Component\Messenger\MessageBusInterface;

#[ORM\Entity]
#[ORM\Table(name: 'health_notifying')]
final class NotifyingEntity
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    public function publish(MessageBusInterface $bus): void
    {
        $bus->dispatch(new \stdClass());
    }
}
