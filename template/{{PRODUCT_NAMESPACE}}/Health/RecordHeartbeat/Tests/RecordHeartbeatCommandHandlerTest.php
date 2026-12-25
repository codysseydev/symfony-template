<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Tests;

use Doctrine\DBAL\Connection;
use Doctrine\DBAL\DriverManager;
use Doctrine\DBAL\Exception\UniqueConstraintViolationException;
use Doctrine\ORM\EntityManagerInterface;
use Framework\Bus\CommandBus;
use PHPUnit\Framework\Attributes\DataProvider;
use PHPUnit\Framework\Attributes\Test;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\Heartbeat;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedEvent;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\HeartbeatRecordedLogListener;
use {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat\RecordHeartbeatCommand;
use Symfony\Bundle\FrameworkBundle\Test\KernelTestCase;
use Symfony\Component\Messenger\Exception\ValidationFailedException;
use Zenstruck\Foundry\Attribute\ResetDatabase;
use Zenstruck\Messenger\Test\InteractsWithMessenger;

#[ResetDatabase]
final class RecordHeartbeatCommandHandlerTest extends KernelTestCase
{
    use InteractsWithMessenger;

    private const string HEARTBEAT_ID = '019b5276-8c00-7000-8000-000000000001';

    private Connection $secondConnection;

    private HeartbeatLogSpy $log;

    #[\Override]
    protected function setUp(): void
    {
        $connection = self::getContainer()->get(Connection::class);
        self::assertInstanceOf(Connection::class, $connection);

        // A connection of its own sees committed rows only.
        $this->secondConnection = DriverManager::getConnection($connection->getParams());
        $this->log = new HeartbeatLogSpy($this->secondConnection);

        self::getContainer()->set(HeartbeatRecordedLogListener::class, new HeartbeatRecordedLogListener($this->log));
    }

    #[\Override]
    protected function tearDown(): void
    {
        $this->secondConnection->close();

        parent::tearDown();
    }

    #[Test]
    public function itRecordsTheHeartbeatAndDispatchesTheEvent(): void
    {
        $reportedAt = new \DateTimeImmutable('2026-01-02T03:04:05+00:00');

        $this->commandBus()->dispatch(new RecordHeartbeatCommand(self::HEARTBEAT_ID, 'queue', $reportedAt));

        $this->entityManager()->clear();
        $heartbeat = $this->entityManager()->find(Heartbeat::class, self::HEARTBEAT_ID);

        self::assertInstanceOf(Heartbeat::class, $heartbeat);
        self::assertSame('queue', $heartbeat->processName);
        self::assertSame('2026-01-02T03:04:05+00:00', $heartbeat->reportedAt->format(\DATE_ATOM));

        $events = $this->bus('event.bus')->dispatched()->messages(HeartbeatRecordedEvent::class);

        self::assertCount(1, $events);
        self::assertSame(self::HEARTBEAT_ID, $events[0]->heartbeatId);
        self::assertSame('queue', $events[0]->processName);
        self::assertSame($reportedAt, $events[0]->reportedAt);
    }

    #[Test]
    public function theListenerRunsAfterTheTransactionHasCommitted(): void
    {
        $this->commandBus()->dispatch($this->command('queue'));

        self::assertSame([['queue']], $this->log->committedProcessNames);
        self::assertSame([[
            'heartbeat_id' => self::HEARTBEAT_ID,
            'process_name' => 'queue',
            'reported_at' => '2026-01-02T03:04:05+00:00',
        ]], $this->log->lines);
    }

    #[Test]
    public function theListenerNeverRunsWhenTheTransactionFails(): void
    {
        // The id is taken, so the INSERT fails when the middleware flushes, after
        // the handler has dispatched its event.
        HeartbeatFactory::createOne(['id' => self::HEARTBEAT_ID, 'processName' => 'scheduler']);
        $this->entityManager()->clear();

        $failure = null;

        try {
            $this->commandBus()->dispatch($this->command('queue'));
        } catch (UniqueConstraintViolationException $uniqueConstraintViolationException) {
            $failure = $uniqueConstraintViolationException;
        }

        self::assertInstanceOf(UniqueConstraintViolationException::class, $failure);
        self::assertCount(1, $this->bus('event.bus')->dispatched()->messages(HeartbeatRecordedEvent::class));
        self::assertSame([], $this->log->lines);
        self::assertSame(['scheduler'], $this->committedProcessNames());
    }

    #[Test]
    #[DataProvider('invalidCommands')]
    public function anInvalidCommandNeverReachesTheHandler(string $heartbeatId, string $processName, string $invalidProperty): void
    {
        $failure = null;

        try {
            $this->commandBus()->dispatch(new RecordHeartbeatCommand($heartbeatId, $processName, new \DateTimeImmutable('2026-01-02T03:04:05+00:00')));
        } catch (ValidationFailedException $validationFailedException) {
            $failure = $validationFailedException;
        }

        self::assertInstanceOf(ValidationFailedException::class, $failure);
        self::assertCount(1, $failure->getViolations());
        self::assertSame($invalidProperty, $failure->getViolations()->get(0)->getPropertyPath());
        self::assertCount(0, $this->bus('event.bus')->dispatched()->messages(HeartbeatRecordedEvent::class));
        self::assertSame([], $this->committedProcessNames());
    }

    /**
     * @return iterable<string, array{string, string, string}>
     */
    public static function invalidCommands(): iterable
    {
        yield 'an empty id' => ['', 'queue', 'heartbeatId'];
        yield 'an id that is not a UUID v7' => ['f47ac10b-58cc-4372-a567-0e02b2c3d479', 'queue', 'heartbeatId'];
        yield 'a blank process name' => [self::HEARTBEAT_ID, '', 'processName'];
        yield 'a process name that is too long' => [self::HEARTBEAT_ID, str_repeat('a', Heartbeat::PROCESS_NAME_MAX_LENGTH + 1), 'processName'];
    }

    private function command(string $processName): RecordHeartbeatCommand
    {
        return new RecordHeartbeatCommand(self::HEARTBEAT_ID, $processName, new \DateTimeImmutable('2026-01-02T03:04:05+00:00'));
    }

    /**
     * @return list<mixed>
     */
    private function committedProcessNames(): array
    {
        return $this->secondConnection->fetchFirstColumn('select process_name from health_heartbeats');
    }

    private function commandBus(): CommandBus
    {
        $commandBus = self::getContainer()->get(CommandBus::class);
        self::assertInstanceOf(CommandBus::class, $commandBus);

        return $commandBus;
    }

    private function entityManager(): EntityManagerInterface
    {
        $entityManager = self::getContainer()->get(EntityManagerInterface::class);
        self::assertInstanceOf(EntityManagerInterface::class, $entityManager);

        return $entityManager;
    }
}
