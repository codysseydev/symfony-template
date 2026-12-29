<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;
use Doctrine\Bundle\DoctrineBundle\Attribute\AsEntityListener;
use Doctrine\ORM\EntityManagerInterface;
use Doctrine\ORM\Events;
use Symfony\Component\EventDispatcher\Attribute\AsEventListener;
use Symfony\Component\HttpKernel\KernelEvents;

/**
 * Collects in the entity listener and flushes after the response, outside Doctrine's own flush. The SYM-078 check
 * reports that flush(), so SYM-078 is left out.
 */
#[AsEntityListener(event: Events::postUpdate, method: 'collect', entity: Heartbeat::class)]
final class BufferedHeartbeatListener
{
    private int $pending = 0;

    public function __construct(private readonly EntityManagerInterface $entityManager) {}

    public function collect(): void
    {
        ++$this->pending;
    }

    #[AsEventListener(event: KernelEvents::TERMINATE)]
    public function store(): void
    {
        if ($this->pending > 0) {
            $this->entityManager->flush();
        }
    }
}
