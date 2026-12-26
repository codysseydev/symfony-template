<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\Common\Collections\ArrayCollection;
use Doctrine\Common\Collections\Collection;
use Doctrine\ORM\Mapping as ORM;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;

#[ORM\Entity]
#[ORM\Table(name: 'health_eager')]
final class EagerAssociations
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    #[ORM\ManyToOne(targetEntity: Heartbeat::class, fetch: 'EAGER')]
    public ?Heartbeat $manyToOne = null;

    #[ORM\OneToOne(targetEntity: Heartbeat::class, fetch: 'EAGER')]
    public ?Heartbeat $oneToOne = null;

    /** @var Collection<int, Heartbeat> */
    #[ORM\OneToMany(targetEntity: Heartbeat::class, mappedBy: 'owner', fetch: 'EAGER')]
    public Collection $oneToMany;

    /** @var Collection<int, Heartbeat> */
    #[ORM\ManyToMany(targetEntity: Heartbeat::class, fetch: 'EAGER')]
    public Collection $manyToMany;

    public function __construct()
    {
        $this->oneToMany = new ArrayCollection();
        $this->manyToMany = new ArrayCollection();
    }
}
