<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Dto;

final readonly class OrderSummaryDto
{
    public function __construct(public int $total) {}
}
