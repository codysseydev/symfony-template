<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Tests;

use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\Test;
use Psr\Log\AbstractLogger;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedEvent;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedLogListener;
use Symfony\Bundle\FrameworkBundle\Console\Application;
use Symfony\Bundle\FrameworkBundle\Test\KernelTestCase;
use Symfony\Component\Console\Input\StringInput;
use Symfony\Component\Console\Output\BufferedOutput;
use Symfony\Component\Messenger\Envelope;
use Symfony\Component\Messenger\Exception\HandlerFailedException;
use Symfony\Component\Messenger\Exception\UnrecoverableMessageHandlingException;
use Symfony\Component\Messenger\MessageBusInterface;
use Symfony\Component\Messenger\Stamp\TransportMessageIdStamp;
use Symfony\Component\Messenger\Stamp\TransportNamesStamp;
use Symfony\Component\Messenger\Transport\Receiver\ListableReceiverInterface;
use Zenstruck\Foundry\Attribute\ResetDatabase;

/**
 * The failure transport of config/packages/framework.php, on the real table. The
 * retry command is read from docs/ARCHITECTURE.md, so the documented command is
 * the tested one.
 */
#[ResetDatabase]
final class FailedHeartbeatMessageTest extends KernelTestCase
{
    #[Test]
    #[DataProvider('failures')]
    public function aFailedMessageIsKeptUntilARetrySucceeds(\Exception $failure, int $attempts): void
    {
        $log = new class ($failure) extends AbstractLogger {
            public int $calls = 0;

            public function __construct(public ?\Exception $failure) {}

            #[\Override]
            public function log($level, string|\Stringable $message, array $context = []): void
            {
                ++$this->calls;

                if ($this->failure instanceof \Exception) {
                    throw $this->failure;
                }
            }
        };
        self::getContainer()->set(HeartbeatRecordedLogListener::class, new HeartbeatRecordedLogListener($log));

        $this->eventBus()->dispatch(
            new HeartbeatRecordedEvent('019b5276-8c00-7000-8000-000000000001', 'queue', new \DateTimeImmutable('2026-01-02T03:04:05+00:00')),
            [new TransportNamesStamp(['async'])],
        );
        $this->consumeAsyncAndFail();
        self::assertSame($attempts, $log->calls);

        // More rounds than the three retries of a transport.
        for ($round = 2; $round <= 6; ++$round) {
            $this->runDocumentedRetry();
            $this->consumeAsyncAndFail();
            self::assertSame($round * $attempts, $log->calls);
        }

        $log->failure = null;
        $this->runDocumentedRetry();

        self::assertSame(1, self::consumeQueuedMessages('async'));
        self::assertCount(0, $this->failedMessages());
    }

    /**
     * @return iterable<string, array{\Exception, int}>
     */
    public static function failures(): iterable
    {
        yield 'a failure that is retried three times' => [new \RuntimeException('The log is broken.'), 4];
        yield 'a failure that is never retried' => [new UnrecoverableMessageHandlingException('The log is gone.'), 1];
    }

    private function consumeAsyncAndFail(): void
    {
        try {
            self::consumeQueuedMessages('async');
            self::fail('The listener did not fail.');
        } catch (HandlerFailedException) {
            self::assertQueuedMessageCount(0, 'async');
        }
    }

    private function runDocumentedRetry(): void
    {
        $failed = $this->failedMessages();
        self::assertCount(1, $failed);
        self::assertInstanceOf(HeartbeatRecordedEvent::class, $failed[0]->getMessage());

        $guide = (string) file_get_contents(dirname(__DIR__, 4) . '/docs/ARCHITECTURE.md');
        self::assertSame(1, preg_match('~^php bin/console (messenger:failed:retry <id>[^#\n]*)~m', $guide, $command));

        $id = $failed[0]->last(TransportMessageIdStamp::class)?->getId();
        self::assertIsScalar($id);

        $input = new StringInput(str_replace('<id>', (string) $id, $command[1]));
        $input->setInteractive(false);

        self::assertNotNull(self::$kernel);
        $console = new Application(self::$kernel);
        $console->setAutoExit(false);
        $console->setCatchExceptions(false);

        self::assertSame(0, $console->run($input, new BufferedOutput()));
        self::assertQueuedMessageCount(1, 'async', message: \sprintf(
            'The retry did not send the message back to async, and the failure transport lists %d messages.',
            count($this->failedMessages()),
        ));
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
