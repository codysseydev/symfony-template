<?php

declare(strict_types=1);

namespace Tests\Architecture;

use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase;

/**
 * Rules about configuration files that PHPStan and PHPArkitect do not read. The
 * settings come from ProjectConfiguration (prod, as written). Each test collects
 * what is wrong and ends with one assertion, so a run with nothing to find is
 * still a checked run.
 */
final class ConfigurationTest extends TestCase
{
    private const string FOUNDRY_EXTENSION = \Zenstruck\Foundry\PHPUnit\FoundryExtension::class;

    /**
     * SYM-038: a firewall with a login has login throttling. login_throttling
     * with no value (null) counts as on, so only false or a missing key is off.
     */
    #[Test]
    public function itThrottlesEveryLogin(): void
    {
        $offenders = [];
        $firewalls = ProjectConfiguration::security()['firewalls'] ?? [];

        foreach (is_array($firewalls) ? $firewalls : [] as $name => $firewall) {
            if (!is_array($firewall)) {
                continue;
            }

            foreach (['json_login', 'form_login'] as $login) {
                if (self::isOn($firewall, $login) && !self::isOn($firewall, 'login_throttling')) {
                    $offenders[] = sprintf("firewall '%s' has %s but no login_throttling", $name, $login);
                }
            }
        }

        self::assertSame(
            [],
            $offenders,
            "SYM-038: a login must be rate limited, or anyone can guess passwords without limit.\n"
            . "In config/packages/security.php add 'login_throttling' => null to the firewall (it needs symfony/rate-limiter), or pass ['max_attempts' => 5].\n"
            . implode("\n", $offenders),
        );
    }

    /**
     * SYM-092: messages are routed by their class name, never by '*' or by an interface.
     */
    #[Test]
    public function itRoutesMessagesByClassName(): void
    {
        $offenders = [];
        $routing = ProjectConfiguration::messenger()['routing'] ?? [];

        foreach (is_array($routing) ? array_keys($routing) : [] as $key) {
            $key = (string) $key;

            if ('*' === $key) {
                $offenders[] = "routing key '*' sends every message to a transport";
            } elseif (interface_exists($key)) {
                $offenders[] = sprintf("routing key '%s' is an interface", $key);
            }
        }

        self::assertSame(
            [],
            $offenders,
            "SYM-092: a message must not reach a transport by accident, so it is routed by its own class name.\n"
            . "In config/packages/framework.php under messenger.routing, use the message class as the key, for example SendWelcomeEmail::class => 'async'.\n"
            . implode("\n", $offenders),
        );
    }

    /**
     * SYM-093: a transport retries and has a failure transport, or a failed message is lost.
     * sync:// and in-memory:// transports never retry, and a failure transport is where
     * messages end up, so those are skipped. The literal DSN is read, not the env variable,
     * so async is checked even though phpunit.xml sets it to in-memory://.
     */
    #[Test]
    public function itGivesEveryTransportARetryStrategyAndAFailureTransport(): void
    {
        $offenders = [];
        $messenger = ProjectConfiguration::messenger();
        $transports = is_array($messenger['transports'] ?? null) ? $messenger['transports'] : [];

        $failureTransports = [];

        if (is_string($messenger['failure_transport'] ?? null)) {
            $failureTransports[] = $messenger['failure_transport'];
        } else {
            $offenders[] = 'no failure_transport is set';
        }

        foreach ($transports as $transport) {
            if (is_array($transport) && is_string($transport['failure_transport'] ?? null)) {
                $failureTransports[] = $transport['failure_transport'];
            }
        }

        foreach ($transports as $name => $transport) {
            $dsn = is_array($transport) && is_string($transport['dsn'] ?? null) ? $transport['dsn'] : '';

            if (str_starts_with($dsn, 'sync://') || str_starts_with($dsn, 'in-memory://') || in_array($name, $failureTransports, true)) {
                continue;
            }

            if (!is_array($transport) || [] === ($transport['retry_strategy'] ?? [])) {
                $offenders[] = sprintf("transport '%s' has no retry_strategy", $name);
            }
        }

        self::assertSame(
            [],
            $offenders,
            "SYM-093: a message that fails must be retried and then kept, not dropped.\n"
            . "In config/packages/framework.php set failure_transport under messenger, and give each transport a retry_strategy, for example ['max_retries' => 3, 'delay' => 1000, 'multiplier' => 2].\n"
            . implode("\n", $offenders),
        );
    }

    /**
     * SYM-110: the Foundry extension resets the database between tests. The file is parsed,
     * so a line in an XML comment does not count.
     */
    #[Test]
    public function itRegistersTheFoundryExtension(): void
    {
        $document = new \DOMDocument();
        $loaded = $document->load(dirname(__DIR__, 2) . '/phpunit.xml');

        $found = $loaded && (new \DOMXPath($document))
            ->query(sprintf('/phpunit/extensions/bootstrap[@class="%s"]', self::FOUNDRY_EXTENSION))?->length > 0;

        self::assertSame(
            [],
            $found ? [] : ['phpunit.xml has no Foundry extension'],
            "SYM-110: database tests need the Foundry extension to reset their state.\n"
            . 'In phpunit.xml add <extensions><bootstrap class="' . self::FOUNDRY_EXTENSION . '"/></extensions> inside <phpunit>, and do not comment it out.',
        );
    }

    /**
     * @param array<array-key, mixed> $settings
     */
    private static function isOn(array $settings, string $key): bool
    {
        return array_key_exists($key, $settings) && false !== $settings[$key];
    }
}
