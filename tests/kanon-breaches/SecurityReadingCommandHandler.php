<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Bundle\SecurityBundle\Security;
use Symfony\Component\Messenger\Attribute\AsMessageHandler;

#[AsMessageHandler(bus: 'command.bus')]
final readonly class SecurityReadingCommandHandler
{
    public function __construct(private Security $security) {}

    public function __invoke(\stdClass $command): void
    {
        $this->security->getUser();
    }
}
