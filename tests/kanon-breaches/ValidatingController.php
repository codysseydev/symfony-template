<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\Validator\Validator\ValidatorInterface;

final readonly class ValidatingController
{
    public function __construct(private ValidatorInterface $validator) {}

    public function __invoke(\stdClass $input): int
    {
        return count($this->validator->validate($input));
    }
}
