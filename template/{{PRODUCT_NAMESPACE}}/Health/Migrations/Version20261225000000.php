<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Migrations;

use Doctrine\DBAL\Schema\Schema;
use Doctrine\Migrations\AbstractMigration;

final class Version20261225000000 extends AbstractMigration
{
    #[\Override]
    public function getDescription(): string
    {
        return 'Create health_heartbeats.';
    }

    /**
     * MySQL commits implicitly on DDL, so there is no transaction left to commit.
     */
    #[\Override]
    public function isTransactional(): bool
    {
        return false;
    }

    #[\Override]
    public function up(Schema $schema): void
    {
        $this->addSql('CREATE TABLE health_heartbeats (id VARCHAR(36) NOT NULL, process_name VARCHAR(100) NOT NULL, reported_at DATETIME NOT NULL, PRIMARY KEY (id)) DEFAULT CHARACTER SET utf8mb4');
    }

    #[\Override]
    public function down(Schema $schema): void
    {
        $this->addSql('DROP TABLE health_heartbeats');
    }
}
