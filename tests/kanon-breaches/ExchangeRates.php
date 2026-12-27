<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

final class ExchangeRates
{
    private static ?self $instance = null;

    public static function getInstance(): self
    {
        return self::$instance ??= new self();
    }
}
