<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Doctrine\Common\Collections\ArrayCollection;
use Doctrine\Common\Collections\Collection;
use Doctrine\ORM\Mapping as ORM;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;

#[ORM\Entity]
#[ORM\Table(name: 'health_eager_positional')]
final class PositionalEagerAssociation
{
    #[ORM\Id]
    #[ORM\Column(length: 36)]
    public string $id = '';

    #[ORM\ManyToOne(Heartbeat::class, [], 'EAGER')]
    public ?Heartbeat $manyToOne = null;

    #[ORM\OneToOne(Heartbeat::class, null, null, [], 'EAGER')]
    public ?Heartbeat $oneToOne = null;

    /** @var Collection<int, Heartbeat> */
    #[ORM\OneToMany(Heartbeat::class, 'owner', [], 'EAGER')]
    public Collection $oneToMany;

    /** @var Collection<int, Heartbeat> */
    #[ORM\ManyToMany(Heartbeat::class, null, null, [], 'EAGER')]
    public Collection $manyToMany;

    public function __construct()
    {
        $this->oneToMany = new ArrayCollection();
        $this->manyToMany = new ArrayCollection();
    }
}
