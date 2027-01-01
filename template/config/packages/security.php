<?php

declare(strict_types=1);

use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;
use Symfony\Component\Security\Core\User\PasswordAuthenticatedUserInterface;

return static function (ContainerConfigurator $container): void {
    $container->extension('security', [
        'password_hashers' => [
            PasswordAuthenticatedUserInterface::class => 'auto',
        ],
        'providers' => [
            'users_in_memory' => ['memory' => null],
        ],
        'firewalls' => [
            'dev' => [
                'pattern' => '^/(_profiler|_wdt|assets|build)/',
                'security' => false,
            ],
            // There is no authenticator yet, so every path under /api answers 401 except
            // the public ones listed in access_control below. A product adds a login or
            // lists the path as public.
            'main' => [
                'lazy' => true,
                'provider' => 'users_in_memory',
            ],
        ],
        // The first entry that matches a path wins, so the public paths come first.
        'access_control' => [
            ['path' => '^/api/health/status$', 'roles' => 'PUBLIC_ACCESS'],
            ['path' => '^/api/', 'roles' => 'IS_AUTHENTICATED_FULLY'],
        ],
    ]);

    if ('test' === $container->env()) {
        // The lowest cost each algorithm accepts, so tests that hash a password stay fast.
        $container->extension('security', [
            'password_hashers' => [
                PasswordAuthenticatedUserInterface::class => [
                    'algorithm' => 'auto',
                    'cost' => 4,
                    'time_cost' => 3,
                    'memory_cost' => 10,
                ],
            ],
        ]);
    }
};
