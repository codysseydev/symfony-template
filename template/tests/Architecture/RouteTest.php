<?php

declare(strict_types=1);

namespace Tests\Architecture;

use PHPUnit\Framework\Attributes\Test;
use Symfony\Bundle\FrameworkBundle\Test\WebTestCase;
use Symfony\Component\Routing\Generator\UrlGeneratorInterface;
use Symfony\Component\Routing\Loader\DelegatingLoader;
use Symfony\Component\Routing\Route;
use Symfony\Component\Routing\RouteCollection;
use Symfony\Component\Routing\RouterInterface;

/**
 * Rules about the routes the router really has. The kernel is booted in the test
 * environment, because routes do not differ between environments.
 */
final class RouteTest extends WebTestCase
{
    private const string PREFIX = '/api';

    private const array CHANGING_METHODS = ['POST', 'PUT', 'PATCH', 'DELETE'];

    /**
     * Names of routes that are open without a login on purpose and change state, for
     * example a signup or a webhook. Add the route name here and list its path as
     * PUBLIC_ACCESS in config/packages/security.php, above the ^/api/ entry.
     *
     * @var list<string>
     */
    private const array PUBLIC_ROUTES = [];

    /**
     * Values for path variables that have no default. The first one that matches the
     * route's requirement is used: an integer, a word, a UUIDv7, a ULID, a date.
     *
     * @var list<string>
     */
    private const array SAMPLE_VALUES = [
        '1',
        'sample',
        '0190a8f4-7b2e-7c3a-9d41-5e6f7a8b9c0d',
        '01J0A8F47B2E7C3A9D415E6F7A',
        '2026-01-15',
    ];

    /**
     * SYM-037: the prefix is set once, where the module's route file is imported. A
     * route path in a module does not repeat it, and every module route ends up under it.
     */
    #[Test]
    public function itPutsEveryModuleRouteUnderTheApiPrefix(): void
    {
        self::bootKernel();

        $router = self::getContainer()->get('router');
        self::assertInstanceOf(RouterInterface::class, $router);
        $loader = self::getContainer()->get('routing.loader');
        self::assertInstanceOf(DelegatingLoader::class, $loader);

        $offenders = [];
        $all = $router->getRouteCollection();

        foreach (ProductModules::names() as $module) {
            $file = dirname(__DIR__, 2) . '/' . ProductModules::namespace() . '/' . $module . '/' . strtolower($module) . '-routes.php';
            $own = $loader->load($file);
            self::assertInstanceOf(RouteCollection::class, $own);

            foreach ($own as $name => $route) {
                $path = $route->getPath();

                if (self::PREFIX === $path || str_starts_with($path, self::PREFIX . '/')) {
                    $offenders[] = sprintf("route '%s' (%s): its own path '%s' repeats the prefix", $name, $module, $path);
                }

                $routed = $all->get($name);

                if (!$routed instanceof Route) {
                    $offenders[] = sprintf("route '%s' (%s): the router does not have it", $name, $module);
                } elseif (!str_starts_with($routed->getPath(), self::PREFIX . '/')) {
                    $offenders[] = sprintf("route '%s' (%s): the router path '%s' is not under %s/", $name, $module, $routed->getPath(), self::PREFIX);
                }
            }
        }

        self::assertSame(
            [],
            $offenders,
            'SYM-037: all module routes live under ' . self::PREFIX . ", which is set once in config/routes.php with ->prefix('" . self::PREFIX . "').\n"
            . "Remove '" . self::PREFIX . "' from the #[Route] path in the controller, and check that config/routes.php still has the prefix.\n"
            . implode("\n", $offenders),
        );
    }

    /**
     * SYM-062: a route that changes state refuses a request without a login. The
     * methods are sent without a session, and a 401 or 403 is expected.
     */
    #[Test]
    public function itRefusesEveryStateChangingRouteWithoutALogin(): void
    {
        $client = self::createClient();
        $router = self::getContainer()->get('router');
        self::assertInstanceOf(RouterInterface::class, $router);

        $offenders = [];

        foreach ($router->getRouteCollection() as $name => $route) {
            if (in_array($name, self::PUBLIC_ROUTES, true)) {
                continue;
            }

            $methods = [] === $route->getMethods() ? self::CHANGING_METHODS : array_intersect(self::CHANGING_METHODS, $route->getMethods());

            foreach ($methods as $method) {
                $url = $this->urlOf($router, $name, $route);

                if (null === $url) {
                    $offenders[] = sprintf("route '%s': no sample value matches the requirements of its path variables", $name);
                    break;
                }

                $client->request($method, $url);
                $status = $client->getResponse()->getStatusCode();

                if (!in_array($status, [401, 403], true)) {
                    $offenders[] = sprintf("%s %s (route '%s') answered %d without a login", $method, $route->getPath(), $name, $status);
                }
            }
        }

        self::assertSame(
            [],
            $offenders,
            "SYM-062: a route that changes state needs a login.\n"
            . 'If the path is under ' . self::PREFIX . "/, it is protected by access_control in config/packages/security.php: check that its ^/api/ entry is not shadowed by a PUBLIC_ACCESS entry above it.\n"
            . "If the route is public on purpose, add its name to PUBLIC_ROUTES in tests/Architecture/RouteTest.php.\n"
            . "If a path variable has no sample value, add one to SAMPLE_VALUES in the same file.\n"
            . implode("\n", $offenders),
        );
    }

    private function urlOf(RouterInterface $router, string $name, Route $route): ?string
    {
        $parameters = [];

        foreach ($route->compile()->getVariables() as $variable) {
            if (array_key_exists($variable, $route->getDefaults())) {
                continue;
            }

            $requirement = $route->getRequirement($variable);
            $sample = null;

            foreach (self::SAMPLE_VALUES as $value) {
                if (null === $requirement || 1 === preg_match('{^(?:' . $requirement . ')$}D', $value)) {
                    $sample = $value;
                    break;
                }
            }

            if (null === $sample) {
                return null;
            }

            $parameters[$variable] = $sample;
        }

        return $router->generate($name, $parameters, UrlGeneratorInterface::ABSOLUTE_URL);
    }
}
