<?php

declare(strict_types=1);

namespace Framework\Cors;

use Symfony\Component\DependencyInjection\EnvVarProcessorInterface;
use Symfony\Component\DependencyInjection\Exception\RuntimeException;

/**
 * Reads FRONTEND_URL as `%env(frontend_origin:FRONTEND_URL)%` for nelmio_cors.
 *
 * nelmio_cors treats `*` in `allow_origin` as "allow every origin", and with
 * `allow_credentials` on that would let any site read the API with the visitor's
 * cookies. This processor accepts one exact origin (scheme, host, optional port,
 * no path) and throws on anything else, so `*`, a regex or a URL with a path
 * never reaches the bundle.
 *
 * An empty value means no frontend is configured. It resolves to NO_ORIGIN,
 * which no browser sends as an Origin header, so nothing is allowed. A plain
 * empty string would match a request with an empty Origin header.
 */
final readonly class FrontendOriginEnvProcessor implements EnvVarProcessorInterface
{
    public const string NO_ORIGIN = 'no-frontend-origin';

    private const string ORIGIN_PATTERN = '#^https?://(?:[a-z0-9](?:[a-z0-9.-]*[a-z0-9])?|\[[0-9a-f:]+\])(?::[0-9]{1,5})?$#i';

    public function getEnv(string $prefix, string $name, \Closure $getEnv): string
    {
        $value = $getEnv($name);

        if (!\is_string($value) || '' === trim($value)) {
            return self::NO_ORIGIN;
        }

        $value = trim($value);

        if (1 !== preg_match(self::ORIGIN_PATTERN, $value)) {
            throw new RuntimeException(\sprintf('Environment variable "%s" must be one exact origin such as "http://localhost:3000": a scheme, a host and an optional port, with no path, no trailing slash and no wildcard.', $name));
        }

        return $value;
    }

    public static function getProvidedTypes(): array
    {
        return ['frontend_origin' => 'string'];
    }
}
