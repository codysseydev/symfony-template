<?php

declare(strict_types=1);

use Symfony\Component\DependencyInjection\Loader\Configurator\ContainerConfigurator;

return static function (ContainerConfigurator $container): void {
    $container->extension('framework', [
        'secret' => '%env(APP_SECRET)%',
        'http_method_override' => false,
        'handle_all_throwables' => true,
        'php_errors' => ['log' => true],
        // Routes scheduled messages through the messenger routing config. Default in Symfony 9.0.
        'scheduler' => ['use_messenger_routing' => true],
        'messenger' => [
            // Three buses. Handlers and listeners pick one with #[AsMessageHandler(bus: ...)].
            // The default middleware stays enabled on all of them: it holds
            // dispatch_after_current_bus, which keeps an event back until the
            // command's transaction has committed.
            'default_bus' => 'command.bus',
            'buses' => [
                'command.bus' => [
                    'middleware' => ['validation', 'doctrine_transaction'],
                ],
                'query.bus' => [],
                'event.bus' => [
                    'default_middleware' => ['enabled' => true, 'allow_no_handlers' => true],
                ],
            ],
            // Messages routed here run in the `queue` container (messenger:consume async).
            'transports' => [
                'async' => ['dsn' => '%env(MESSENGER_TRANSPORT_DSN)%'],
            ],
        ],
    ]);

    if ('test' === $container->env()) {
        $container->extension('framework', [
            'test' => true,
            // phpunit.xml turns debug off, which would skip the route parameter check here too.
            'router' => ['strict_requirements' => true],
        ]);
    }
};
