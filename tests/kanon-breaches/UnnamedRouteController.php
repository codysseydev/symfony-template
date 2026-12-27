<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\HttpFoundation\Response;
use Symfony\Component\Routing\Attribute\Route;

final readonly class UnnamedRouteController
{
    #[Route('/api/breaches/unnamed', methods: ['GET'])]
    public function unnamed(): Response
    {
        return new Response('');
    }

    #[Route('/api/breaches/two-segments', name: 'breaches.show', methods: ['GET'])]
    public function twoSegments(): Response
    {
        return new Response('');
    }
}
