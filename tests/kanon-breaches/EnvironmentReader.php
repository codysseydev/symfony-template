<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

final readonly class EnvironmentReader
{
    public function isEuropean(): bool
    {
        return getenv('REGION') === 'eu' || ($_ENV['REGION'] ?? '') === 'eu' || ($_SERVER['REGION'] ?? '') === 'eu';
    }
}
