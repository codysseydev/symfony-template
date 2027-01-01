<?php

declare(strict_types=1);

namespace Tests\Architecture;

use Framework\Kernel;
use Symfony\Component\DependencyInjection\ContainerBuilder;
use Symfony\Component\HttpKernel\Kernel as SymfonyKernel;

/**
 * Returns the security and messenger settings as the project wrote them, before
 * Symfony merges them and adds its defaults.
 *
 * Raw: Symfony fills in a missing retry_strategy and turns a null login_throttling
 * into a full array, so the resolved settings cannot show that a setting is missing.
 *
 * Prod: a test environment may switch things off (phpunit.xml sets the async
 * transport to in-memory://), and prod is what runs live. The kernel is built
 * but not compiled, so no service is created and no database is needed. Building
 * it creates var/cache/prod.
 */
final class ProjectConfiguration
{
    private static ?ContainerBuilder $container = null;

    /**
     * @return array<array-key, mixed>
     */
    public static function security(): array
    {
        return array_replace_recursive([], ...self::extensionConfig('security'));
    }

    /**
     * Settings under framework.messenger and under a top-level messenger key, merged.
     * A transport written as a string (its DSN) becomes ['dsn' => string].
     *
     * @return array<array-key, mixed>
     */
    public static function messenger(): array
    {
        $entries = [];

        foreach (self::extensionConfig('framework') as $framework) {
            if (isset($framework['messenger']) && is_array($framework['messenger'])) {
                $entries[] = $framework['messenger'];
            }
        }

        foreach (self::extensionConfig('messenger') as $messenger) {
            $entries[] = $messenger;
        }

        return array_replace_recursive([], ...array_map(self::withTransportArrays(...), $entries));
    }

    /**
     * @param array<array-key, mixed> $messenger
     *
     * @return array<array-key, mixed>
     */
    private static function withTransportArrays(array $messenger): array
    {
        if (isset($messenger['transports']) && is_array($messenger['transports'])) {
            $messenger['transports'] = array_map(
                static fn(mixed $transport): mixed => is_string($transport) ? ['dsn' => $transport] : $transport,
                $messenger['transports'],
            );
        }

        return $messenger;
    }

    /**
     * @return list<array<array-key, mixed>>
     */
    private static function extensionConfig(string $extension): array
    {
        if (!self::$container instanceof ContainerBuilder) {
            $kernel = new Kernel('prod', false);

            // The closure runs inside the kernel, because it calls protected and private methods.
            $build = \Closure::bind(function (): ContainerBuilder {
                $this->initializeBundles();

                return $this->buildContainer();
            }, $kernel, SymfonyKernel::class);

            self::$container = $build();
        }

        return self::$container->getExtensionConfig($extension);
    }
}
