<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Tests;

use PHPUnit\Framework\Attributes\Test;
use Psr\Log\AbstractLogger;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedEvent;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedLogListener;
use Symfony\Bundle\FrameworkBundle\Console\Application;
use Symfony\Bundle\FrameworkBundle\Test\KernelTestCase;
use Symfony\Component\Console\Tester\CommandTester;
use Symfony\Component\Messenger\Envelope;
use Symfony\Component\Messenger\Exception\HandlerFailedException;
use Symfony\Component\Messenger\MessageBusInterface;
use Symfony\Component\Messenger\Stamp\TransportMessageIdStamp;
use Symfony\Component\Messenger\Stamp\TransportNamesStamp;
use Symfony\Component\Messenger\Transport\Receiver\ListableReceiverInterface;
use Zenstruck\Foundry\Attribute\ResetDatabase;

/**
 * The failure transport of config/packages/framework.php, on the real table: a
 * message that keeps failing on `async` is kept there, and the command from
 * docs/ARCHITECTURE.md handles it again.
 */
#[ResetDatabase]
final class FailedHeartbeatMessageTest extends KernelTestCase
{
    #[Test]
    public function aMessageThatKeepsFailingIsKeptAndCanBeRetried(): void
    {
        $log = new class extends AbstractLogger {
            public bool $broken = true;

            public int $calls = 0;

            #[\Override]
            public function log($level, string|\Stringable $message, array $context = []): void
            {
                ++$this->calls;

                if ($this->broken) {
                    throw new \RuntimeException('The log is broken.');
                }
            }
        };
        self::getContainer()->set(HeartbeatRecordedLogListener::class, new HeartbeatRecordedLogListener($log));

        $this->eventBus()->dispatch(
            new HeartbeatRecordedEvent('019b5276-8c00-7000-8000-000000000001', 'queue', new \DateTimeImmutable('2026-01-02T03:04:05+00:00')),
            [new TransportNamesStamp(['async'])],
        );

        try {
            self::consumeQueuedMessages('async');
            self::fail('The listener did not fail.');
        } catch (HandlerFailedException) {
            // The first attempt and the three retries.
            self::assertSame(4, $log->calls);
        }

        self::assertQueuedMessageCount(0, 'async');
        $failed = $this->failedMessages();
        self::assertCount(1, $failed);
        self::assertInstanceOf(HeartbeatRecordedEvent::class, $failed[0]->getMessage());

        $log->broken = false;
        $id = $failed[0]->last(TransportMessageIdStamp::class)?->getId();
        $retry = new CommandTester((new Application(self::$kernel))->find('messenger:failed:retry'));
        $retry->execute(['id' => [$id], '--force' => true]);
        $retry->assertCommandIsSuccessful();

        self::assertSame(5, $log->calls);
        self::assertCount(0, $this->failedMessages());
    }

    /**
     * @return list<Envelope>
     */
    private function failedMessages(): array
    {
        $transport = self::getContainer()->get('messenger.transport.failed');
        self::assertInstanceOf(ListableReceiverInterface::class, $transport);

        return iterator_to_array($transport->all(), false);
    }

    private function eventBus(): MessageBusInterface
    {
        $eventBus = self::getContainer()->get('event.bus');
        self::assertInstanceOf(MessageBusInterface::class, $eventBus);

        return $eventBus;
    }
}
