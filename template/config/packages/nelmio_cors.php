<?php

declare(strict_types=1);

use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

return static function (ContainerConfigurator $container): void {
    // The browser origin of the frontend, for example http://localhost:3000.
    // Empty allows no origin. Set FRONTEND_URL in .env or the environment.
    $container->parameters()->set('env(FRONTEND_URL)', '');

    $container->extension('nelmio_cors', [
        // The defaults apply to every path outside `paths` and allow nothing.
        'defaults' => [
            'allow_origin' => [],
            'allow_credentials' => false,
            'origin_regex' => false,
        ],
        'paths' => [
            '^/api/' => [
                // One exact origin, never `*` (see FrontendOriginEnvProcessor).
                // allow_credentials lets the browser send and accept cookies on
                // fetch(..., {credentials: 'include'}).
                'allow_origin' => ['%env(frontend_origin:FRONTEND_URL)%'],
                'origin_regex' => false,
                'allow_credentials' => true,
                'allow_methods' => ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'],
                'allow_headers' => ['Content-Type', 'Accept', 'X-Requested-With', 'X-XSRF-TOKEN'],
                'expose_headers' => [],
                'max_age' => 600,
            ],
        ],
    ]);
};
