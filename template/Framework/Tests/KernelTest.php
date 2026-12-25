<?php

declare(strict_types=1);

namespace Framework\Tests;

use Framework\Bus\EventBus;
use PHPUnit\Framework\Attributes\Test;
use Symfony\Bundle\FrameworkBundle\Test\KernelTestCase;
use Symfony\Component\Messenger\MessageBusInterface;

final class KernelTest extends KernelTestCase
{
    #[Test]
    public function itBootsWithACommandBusAQueryBusAndAnEventBus(): void
    {
        self::bootKernel();
        $container = self::getContainer();

        self::assertInstanceOf(MessageBusInterface::class, $container->get('command.bus'));
        self::assertInstanceOf(MessageBusInterface::class, $container->get('query.bus'));
        self::assertInstanceOf(MessageBusInterface::class, $container->get('event.bus'));
    }

    #[Test]
    public function anEventWithNoListenerIsAccepted(): void
    {
        $eventBus = self::getContainer()->get(EventBus::class);
        self::assertInstanceOf(EventBus::class, $eventBus);

        // Throws NoHandlerForMessageException when allow_no_handlers is off.
        $eventBus->dispatch(new \stdClass());
    }
}
