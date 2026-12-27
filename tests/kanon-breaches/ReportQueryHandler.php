<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\Messenger\Attribute\AsMessageHandler;

#[AsMessageHandler(bus: 'query.bus')]
final readonly class ReportQueryHandler
{
    /**
     * @return array<string, int>
     */
    public function __invoke(\stdClass $query): array
    {
        return [];
    }

    public function refresh(): void {}
}
