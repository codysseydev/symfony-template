<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\Breaches;

use Symfony\Component\Mailer\MailerInterface;

// Stands in for symfony/mailer, which the template does not require: SYM-020 matches the interface name.
final readonly class MailingService
{
    public function __construct(private MailerInterface $mailer) {}

    public function mailer(): MailerInterface
    {
        return $this->mailer;
    }
}
