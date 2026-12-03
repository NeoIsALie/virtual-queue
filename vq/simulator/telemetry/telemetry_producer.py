import json
import logging

from confluent_kafka import Producer

logger = logging.getLogger(__name__)


class TelemetryProducer:

    def __init__(
        self,
        bootstrap_servers: str,
        topic: str = "telemetry.v1",
    ):
        self.topic = topic
        self.delivery_error = None

        self.producer = Producer(
            {
                "bootstrap.servers": bootstrap_servers,
                "enable.idempotence": True,
                "acks": "all",
                "compression.type": "lz4",
                "linger.ms": 5,
                "delivery.timeout.ms": 30_000,
            }
        )

    def _delivery_callback(
        self,
        error,
        message,
    ) -> None:

        if error is not None:
            self.delivery_error = error

            logger.error(
                "Telemetry delivery failed: %s",
                error,
            )

    def _check_delivery(self) -> None:
        if self.delivery_error is not None:
            raise RuntimeError(f"Kafka delivery failed: {self.delivery_error}")

    def publish(self, event: dict) -> None:

        self._check_delivery()

        value = json.dumps(
            event,
            ensure_ascii=False,
        ).encode("utf-8")

        key = event["unit_uuid"].encode("utf-8")

        while True:

            try:
                self.producer.produce(
                    topic=self.topic,
                    key=key,
                    value=value,
                    on_delivery=self._delivery_callback,
                )

                break

            except BufferError:
                self.producer.poll(0.1)
                self._check_delivery()

        self.producer.poll(0)
        self._check_delivery()

    def publish_batch(
        self,
        events: list[dict],
    ) -> None:

        for event in events:
            self.publish(event)

        self.producer.poll(0)
        self._check_delivery()

    def close(self) -> None:

        remaining = self.producer.flush(timeout=30)

        self._check_delivery()

        if remaining:
            raise RuntimeError(f"{remaining} messages were not delivered")
