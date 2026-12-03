from dataclasses import dataclass
from uuid import uuid4


@dataclass(frozen=True)
class KafkaConfig:
    bootstrap_servers: str = "kafka:29092"

    group_id: str = "site-processor-v1"
    transactional_id: str = "site-processor-site-1"

    site_id: str = "site-1"

    telemetry_topic: str = "telemetry.v1"
    state_topic: str = "state.v1"
    dlq_topic: str = "telemetry.dlq.v1"

    batch_size: int = 10
    batch_timeout: float = 0.25

    transaction_timeout_ms: int = 60_000

    def consumer_config(self) -> dict:
        return {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": self.group_id,
            "enable.auto.commit": False,
            "enable.auto.offset.store": False,
            "auto.offset.reset": "earliest",
            "isolation.level": "read_committed",
            "session.timeout.ms": 10_000,
            "max.poll.interval.ms": 300_000,
        }

    def producer_config(self) -> dict:
        return {
            "bootstrap.servers": self.bootstrap_servers,
            "transactional.id": self.transactional_id,
            "enable.idempotence": True,
            "acks": "all",
            "transaction.timeout.ms": self.transaction_timeout_ms,
            "compression.type": "lz4",
        }

    def restore_consumer_config(self) -> dict:
        return {
            "bootstrap.servers": self.bootstrap_servers,
            "group.id": f"state-restore-{uuid4()}",
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
            "isolation.level": "read_committed",
            "enable.partition.eof": True,
        }
