<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches\Correct;

use Doctrine\DBAL\Schema\Schema;
use Doctrine\Migrations\AbstractMigration;

final class Version20261229000001 extends AbstractMigration
{
    public function up(Schema $schema): void
    {
        $this->addSql('UPDATE health_flushing SET changes = 0');
    }

    public function down(Schema $schema): void
    {
        $this->throwIrreversibleMigrationException('The old counts are not kept.');
    }
}
