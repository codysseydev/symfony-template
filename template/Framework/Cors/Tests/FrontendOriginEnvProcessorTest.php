<?php

declare(strict_types=1);

namespace Framework\Cors\Tests;

use Framework\Cors\FrontendOriginEnvProcessor;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\Test;
use PHPUnit\Framework\TestCase;
use Symfony\Component\DependencyInjection\Exception\RuntimeException;

final class FrontendOriginEnvProcessorTest extends TestCase
{
    #[Test]
    #[DataProvider('exactOrigins')]
    public function itPassesOneExactOriginThrough(string $value): void
    {
        self::assertSame(trim($value), $this->resolve($value));
    }

    /**
     * @return iterable<string, array{string}>
     */
    public static function exactOrigins(): iterable
    {
        yield 'localhost with a port' => ['http://localhost:3000'];
        yield 'https host' => ['https://app.example.com'];
        yield 'host with a hyphen' => ['https://my-app.example.com:8443'];
        yield 'consecutive hyphens' => ['https://deploy-preview-1--site.netlify.app'];
        yield 'punycode host' => ['https://xn--bcher-kva.example'];
        yield 'ipv4' => ['http://127.0.0.1:3000'];
        yield 'ipv6' => ['http://[::1]:3000'];
        yield 'surrounding spaces are trimmed' => [' http://localhost:3000 '];
    }

    #[Test]
    #[DataProvider('emptyValues')]
    public function itResolvesAnEmptyValueToNoOrigin(string $value): void
    {
        self::assertSame(FrontendOriginEnvProcessor::NO_ORIGIN, $this->resolve($value));
    }

    /**
     * @return iterable<string, array{string}>
     */
    public static function emptyValues(): iterable
    {
        yield 'empty' => [''];
        yield 'spaces' => ['   '];
    }

    #[Test]
    #[DataProvider('notExactOrigins')]
    public function itThrowsForAnythingButOneExactOrigin(string $value): void
    {
        $this->expectException(RuntimeException::class);
        $this->resolve($value);
    }

    /**
     * @return iterable<string, array{string}>
     */
    public static function notExactOrigins(): iterable
    {
        yield 'wildcard' => ['*'];
        yield 'wildcard subdomain' => ['https://*.example.com'];
        yield 'regex' => ['https://.*'];
        yield 'trailing slash' => ['http://localhost:3000/'];
        yield 'path' => ['http://localhost:3000/app'];
        yield 'no scheme' => ['localhost:3000'];
        yield 'other scheme' => ['ftp://localhost'];
        yield 'two origins' => ['http://localhost:3000,http://localhost:3001'];
        yield 'null origin' => ['null'];
        yield 'host ending in a hyphen' => ['https://example-'];
        yield 'space inside' => ['http://local host:3000'];
    }

    private function resolve(string $value): string
    {
        return (new FrontendOriginEnvProcessor())->getEnv('frontend_origin', 'FRONTEND_URL', static fn(string $name): string => $value);
    }
}
