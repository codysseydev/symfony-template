<?php

declare(strict_types=1);

use Framework\Bus\CommandBus;
use Framework\Bus\EventBus;
use Framework\Bus\QueryBus;
use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

$product = require __DIR__ . '/../modules.php';

return static function (ContainerConfigurator $container) use ($product): void {
    $services = $container->services()
        ->defaults()
        ->autowire()
        ->autoconfigure();

    $services->load('Framework\\', __DIR__ . '/../Framework/')
        ->exclude([
            __DIR__ . '/../Framework/Kernel.php',
            __DIR__ . '/../Framework/Migrations',
            __DIR__ . '/../Framework/Tests',
            __DIR__ . '/../Framework/**/Tests',
        ]);

    if ('test' === $container->env()) {
        // The container drops a bus that no class injects yet, so a test could not fetch it.
        foreach ([CommandBus::class, QueryBus::class, EventBus::class] as $bus) {
            $services->get($bus)->public();
        }
    }

    // Each module registers its own services in <module>-services.php.
    foreach ($product['modules'] as $module) {
        $container->import(
            __DIR__ . '/../' . $product['namespace'] . '/' . $module . '/' . strtolower($module) . '-services.php',
        );
    }
};
