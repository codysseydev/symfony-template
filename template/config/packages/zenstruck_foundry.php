<?php

declare(strict_types=1);

use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

return static function (ContainerConfigurator $container): void {
    if ('test' !== $container->env()) {
        return;
    }

    // Foundry reports a deprecation when one of these three is not set, and
    // phpunit.xml fails on deprecations.
    $container->extension('zenstruck_foundry', [
        'persistence' => ['flush_once' => true],
        'enable_auto_refresh_with_lazy_objects' => true,
        // `auto` builds the test database with the migrations, so a test fails
        // when a mapping has no migration.
        'orm' => ['reset' => ['mode' => 'auto']],
    ]);
};
