<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

use Symfony\Component\DependencyInjection\Attribute\Autowire;

final readonly class RegionReader
{
    public function __construct(#[Autowire(env: 'APP_ENV')] private string $region) {}

    public function isEuropean(): bool
    {
        return $this->region === 'eu';
    }
}
