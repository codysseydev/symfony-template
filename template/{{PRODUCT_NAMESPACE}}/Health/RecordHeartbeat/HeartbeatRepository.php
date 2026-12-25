<?php

declare(strict_types=1);

namespace {{PRODUCT_NAMESPACE}}\Health\RecordHeartbeat;

interface HeartbeatRepository
{
    public function add(Heartbeat $heartbeat): void;
}
