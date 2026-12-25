<?php

declare(strict_types=1);

use Doctrine\Bundle\DoctrineBundle\DoctrineBundle;
use Doctrine\Bundle\MigrationsBundle\DoctrineMigrationsBundle;
use Nelmio\CorsBundle\NelmioCorsBundle;
use Symfony\Bundle\FrameworkBundle\FrameworkBundle;
use Symfony\Bundle\SecurityBundle\SecurityBundle;
use Zenstruck\Foundry\ZenstruckFoundryBundle;
use Zenstruck\Messenger\Test\ZenstruckMessengerTestBundle;

return [
    FrameworkBundle::class => ['all' => true],
    SecurityBundle::class => ['all' => true],
    DoctrineBundle::class => ['all' => true],
    DoctrineMigrationsBundle::class => ['all' => true],
    NelmioCorsBundle::class => ['all' => true],
    ZenstruckFoundryBundle::class => ['test' => true],
    ZenstruckMessengerTestBundle::class => ['test' => true],
];
