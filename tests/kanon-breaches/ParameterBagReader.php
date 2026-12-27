<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\DependencyInjection\ParameterBag\ParameterBagInterface;

final readonly class ParameterBagReader
{
    public function __construct(private ParameterBagInterface $parameters) {}

    public function environment(): mixed
    {
        return $this->parameters->get('kernel.environment');
    }
}
