<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\HttpFoundation\JsonResponse;
use Symfony\Component\HttpFoundation\Response;

final class ForbiddenResponseController
{
    public function response(): Response
    {
        return new Response('no', 403);
    }

    public function responseNamed(): Response
    {
        return new Response('no', status: Response::HTTP_FORBIDDEN);
    }

    public function json(): JsonResponse
    {
        return new JsonResponse([], 403);
    }

    public function jsonNamed(): JsonResponse
    {
        return new JsonResponse([], status: 403);
    }

    public function notFound(): Response
    {
        return new Response('missing', 404);
    }
}
