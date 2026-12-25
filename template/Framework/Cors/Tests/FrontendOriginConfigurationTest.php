<?php

declare(strict_types=1);

namespace Framework\Cors\Tests;

use Framework\Cors\FrontendOriginEnvProcessor;
use PHPUnit\Framework\Attributes\Test;
use Symfony\Bundle\FrameworkBundle\Test\WebTestCase;
use Symfony\Component\DependencyInjection\Exception\RuntimeException;

/**
 * Boots the kernel with different FRONTEND_URL values. The container is built
 * once with the variable unresolved, so each test only changes the environment.
 */
final class FrontendOriginConfigurationTest extends WebTestCase
{
    private const string VARIABLE = 'FRONTEND_URL';

    /** @var array{env: mixed, server: mixed, process: string|false} */
    private array $original;

    protected function setUp(): void
    {
        $this->original = [
            'env' => $_ENV[self::VARIABLE] ?? null,
            'server' => $_SERVER[self::VARIABLE] ?? null,
            'process' => getenv(self::VARIABLE),
        ];
    }

    protected function tearDown(): void
    {
        self::ensureKernelShutdown();
        $this->restore($_ENV, $this->original['env']);
        $this->restore($_SERVER, $this->original['server']);

        if (false === $this->original['process']) {
            putenv(self::VARIABLE);
        } else {
            putenv(self::VARIABLE . '=' . $this->original['process']);
        }

        parent::tearDown();
    }

    #[Test]
    public function itAllowsNoOriginWhenFrontendUrlIsNotSet(): void
    {
        $this->setFrontendUrl(null);

        $client = self::createClient();
        $client->request('GET', '/api/health/status', server: ['HTTP_ORIGIN' => 'http://localhost:3999']);

        self::assertResponseIsSuccessful();
        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
        self::assertResponseNotHasHeader('Access-Control-Allow-Credentials');
        self::assertSame([FrontendOriginEnvProcessor::NO_ORIGIN], $this->allowedOrigins());
    }

    #[Test]
    public function itAllowsNoOriginWhenFrontendUrlIsEmpty(): void
    {
        $this->setFrontendUrl('');

        $client = self::createClient();
        // A request with an empty Origin header must not match an empty configured origin.
        $client->request('GET', '/api/health/status', server: ['HTTP_ORIGIN' => '']);

        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
        self::assertSame([FrontendOriginEnvProcessor::NO_ORIGIN], $this->allowedOrigins());
    }

    #[Test]
    public function itReadsTheOriginFromFrontendUrl(): void
    {
        $this->setFrontendUrl('http://localhost:4123');

        self::assertSame(['http://localhost:4123'], $this->allowedOrigins());
    }

    #[Test]
    public function itRefusesAWildcardFrontendUrl(): void
    {
        $this->setFrontendUrl('*');

        $this->expectException(RuntimeException::class);
        $this->allowedOrigins();
    }

    /**
     * @return list<string>
     */
    private function allowedOrigins(): array
    {
        self::bootKernel();
        $map = self::getContainer()->getParameter('nelmio_cors.map');

        self::assertIsArray($map);
        self::assertIsArray($map['^/api/'] ?? null);
        self::assertIsArray($map['^/api/']['allow_origin'] ?? null);

        return array_values($map['^/api/']['allow_origin']);
    }

    private function setFrontendUrl(?string $value): void
    {
        self::ensureKernelShutdown();

        if (null === $value) {
            unset($_ENV[self::VARIABLE], $_SERVER[self::VARIABLE]);
            putenv(self::VARIABLE);

            return;
        }

        $_ENV[self::VARIABLE] = $_SERVER[self::VARIABLE] = $value;
        putenv(self::VARIABLE . '=' . $value);
    }

    /**
     * @param array<string, mixed> $globals
     */
    private function restore(array &$globals, mixed $value): void
    {
        if (null === $value) {
            unset($globals[self::VARIABLE]);
        } else {
            $globals[self::VARIABLE] = $value;
        }
    }
}
