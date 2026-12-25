<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Tests;

use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;
use Zenstruck\Foundry\Object\Instantiator;
use Zenstruck\Foundry\Persistence\PersistentObjectFactory;

/**
 * @extends PersistentObjectFactory<Heartbeat>
 */
final class HeartbeatFactory extends PersistentObjectFactory
{
    #[\Override]
    public static function class(): string
    {
        return Heartbeat::class;
    }

    /**
     * @return array{id: string, processName: string, reportedAt: \DateTimeImmutable}
     */
    #[\Override]
    protected function defaults(): array
    {
        return [
            'id' => self::faker()->regexify('[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}'),
            'processName' => self::faker()->word(),
            'reportedAt' => \DateTimeImmutable::createFromMutable(self::faker()->dateTime()),
        ];
    }

    #[\Override]
    protected function initialize(): static
    {
        return $this->instantiateWith(Instantiator::namedConstructor('record'));
    }
}
