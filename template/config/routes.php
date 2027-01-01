<?php

declare(strict_types=1);

use Symfony\Component\Routing\Loader\Configurator\RoutingConfigurator;

$product = require __DIR__ . '/../modules.php';

return static function (RoutingConfigurator $routes) use ($product): void {
    // Each module registers its own routes in <module>-routes.php. The /api prefix is set
    // here once, so the #[Route] paths in the modules do not repeat it.
    foreach ($product['modules'] as $module) {
        $routes->import(
            __DIR__ . '/../' . $product['namespace'] . '/' . $module . '/' . strtolower($module) . '-routes.php',
        )->prefix('/api');
    }
};
