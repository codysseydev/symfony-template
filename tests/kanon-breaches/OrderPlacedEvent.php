<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

final readonly class OrderPlacedEvent
{
    public function __construct(public int $orderId) {}

    public function isLarge(): bool
    {
        return false;
    }
}
