<?php

declare(strict_types=1);

use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

$product = require dirname(__DIR__, 2) . '/modules.php';

return static function (ContainerConfigurator $container) use ($product): void {
    // Each module owns a Migrations/ folder and a migration namespace.
    $paths = [];

    foreach ($product['modules'] as $module) {
        $paths[$product['namespace'] . '\\' . $module . '\\Migrations'] = '%kernel.project_dir%/' . $product['namespace'] . '/' . $module . '/Migrations';
    }

    // The table of the Messenger failure transport belongs to no module. Last, because
    // doctrine:migrations:diff takes the first namespace when no other is chosen.
    $paths['Framework\Migrations'] = '%kernel.project_dir%/Framework/Migrations';

    $container->extension('doctrine_migrations', [
        'migrations_paths' => $paths,
        'enable_profiler' => false,
    ]);
};
