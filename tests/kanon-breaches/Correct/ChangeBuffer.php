<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

final class ChangeBuffer
{
    private int $changes = 0;

    public function add(int $changes): void
    {
        $this->changes += $changes;
    }

    public function flush(): void
    {
        $this->changes = 0;
    }

    public function pending(): int
    {
        return $this->changes;
    }
}
