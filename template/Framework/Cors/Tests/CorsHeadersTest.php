<?php

declare(strict_types=1);

namespace Framework\Cors\Tests;

use PHPUnit\Framework\Attributes\Test;
use Symfony\Bundle\FrameworkBundle\Test\WebTestCase;

/**
 * phpunit.xml sets FRONTEND_URL to http://localhost:3999, not the value in
 * .env.example, so these tests fail when the variable is not what feeds the config.
 */
final class CorsHeadersTest extends WebTestCase
{
    private const string FRONTEND = 'http://localhost:3999';

    private const string FOREIGN = 'https://evil.example';

    #[Test]
    public function itAllowsTheFrontendOriginWithCredentialsOnAnApiResponse(): void
    {
        $client = self::createClient();
        $client->request('GET', '/api/health/status', server: ['HTTP_ORIGIN' => self::FRONTEND]);

        self::assertResponseIsSuccessful();
        self::assertResponseHeaderSame('Access-Control-Allow-Origin', self::FRONTEND);
        self::assertResponseHeaderSame('Access-Control-Allow-Credentials', 'true');
    }

    #[Test]
    public function itAnswersAPreflightBeforeRoutingAndSecurity(): void
    {
        $client = self::createClient();
        // The status route only accepts GET, so without the CORS listener this OPTIONS would be a 405.
        $client->request('OPTIONS', '/api/health/status', server: [
            'HTTP_ORIGIN' => self::FRONTEND,
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD' => 'POST',
            'HTTP_ACCESS_CONTROL_REQUEST_HEADERS' => 'content-type,x-xsrf-token',
        ]);

        self::assertResponseIsSuccessful();
        self::assertResponseHeaderSame('Access-Control-Allow-Origin', self::FRONTEND);
        self::assertResponseHeaderSame('Access-Control-Allow-Credentials', 'true');
        self::assertResponseHeaderSame('Access-Control-Max-Age', '600');

        $response = $client->getResponse();
        self::assertStringContainsString('POST', (string) $response->headers->get('Access-Control-Allow-Methods'));
        $allowedHeaders = strtolower((string) $response->headers->get('Access-Control-Allow-Headers'));
        self::assertStringContainsString('content-type', $allowedHeaders);
        self::assertStringContainsString('x-xsrf-token', $allowedHeaders);
    }

    #[Test]
    public function itAnswersAPreflightForAPathWithNoRoute(): void
    {
        $client = self::createClient();
        $client->request('OPTIONS', '/api/does-not-exist', server: [
            'HTTP_ORIGIN' => self::FRONTEND,
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD' => 'DELETE',
        ]);

        self::assertResponseIsSuccessful();
        self::assertResponseHeaderSame('Access-Control-Allow-Origin', self::FRONTEND);
    }

    #[Test]
    public function itRejectsAPreflightForAMethodItDoesNotAllow(): void
    {
        $client = self::createClient();
        $client->request('OPTIONS', '/api/health/status', server: [
            'HTTP_ORIGIN' => self::FRONTEND,
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD' => 'TRACE',
        ]);

        self::assertResponseStatusCodeSame(405);
    }

    #[Test]
    public function itRejectsAPreflightForAHeaderItDoesNotAllow(): void
    {
        $client = self::createClient();
        $client->request('OPTIONS', '/api/health/status', server: [
            'HTTP_ORIGIN' => self::FRONTEND,
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD' => 'POST',
            'HTTP_ACCESS_CONTROL_REQUEST_HEADERS' => 'x-custom-header',
        ]);

        self::assertResponseStatusCodeSame(400);
    }

    #[Test]
    public function itNeverEchoesAnotherOriginOnAnApiResponse(): void
    {
        $client = self::createClient();
        $client->request('GET', '/api/health/status', server: ['HTTP_ORIGIN' => self::FOREIGN]);

        self::assertResponseIsSuccessful();
        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
        self::assertResponseNotHasHeader('Access-Control-Allow-Credentials');
    }

    #[Test]
    public function itNeverEchoesAnotherOriginOnAPreflight(): void
    {
        $client = self::createClient();
        $client->request('OPTIONS', '/api/health/status', server: [
            'HTTP_ORIGIN' => self::FOREIGN,
            'HTTP_ACCESS_CONTROL_REQUEST_METHOD' => 'POST',
        ]);

        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
    }

    #[Test]
    public function itDoesNotAllowAnOriginThatOnlyStartsWithTheFrontendOrigin(): void
    {
        $client = self::createClient();
        $client->request('GET', '/api/health/status', server: ['HTTP_ORIGIN' => self::FRONTEND . '.evil.example']);

        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
    }

    #[Test]
    public function itKeepsTheCorsHeadersOnAnErrorResponseUnderApi(): void
    {
        $client = self::createClient();
        $client->request('GET', '/api/does-not-exist', server: ['HTTP_ORIGIN' => self::FRONTEND]);

        self::assertResponseStatusCodeSame(404);
        self::assertResponseHeaderSame('Access-Control-Allow-Origin', self::FRONTEND);
        self::assertResponseHeaderSame('Access-Control-Allow-Credentials', 'true');
    }

    #[Test]
    public function itAddsNoCorsHeadersOutsideApi(): void
    {
        $client = self::createClient();
        $client->request('GET', '/does-not-exist', server: ['HTTP_ORIGIN' => self::FRONTEND]);

        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
        self::assertResponseNotHasHeader('Access-Control-Allow-Credentials');
    }

    #[Test]
    public function itAddsNoCorsHeadersWithoutAnOriginHeader(): void
    {
        $client = self::createClient();
        $client->request('GET', '/api/health/status');

        self::assertResponseIsSuccessful();
        self::assertResponseNotHasHeader('Access-Control-Allow-Origin');
    }
}
