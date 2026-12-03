import json
import logging
from dataclasses import asdict

from confluent_kafka import (
    Producer,
    Consumer,
    TopicPartition,
    KafkaError,
    KafkaException,
)

from vq.domain.schemas.state import State
from vq.kafka_processor.kafka_config import KafkaConfig

logger = logging.getLogger(__name__)


class KafkaStateStore:

    def __init__(self, config: KafkaConfig):
        self.config = config

    def save(
        self,
        producer: Producer,
        state: State,
    ) -> None:

        snapshot = {
            "schema_version": 1,
            "site_id": self.config.site_id,
            "state": asdict(state),
        }

        producer.produce(
            topic=self.config.state_topic,
            key=self.config.site_id,
            value=json.dumps(snapshot).encode("utf-8"),
        )

    def restore(self) -> State | None:

        consumer = Consumer(self.config.restore_consumer_config())

        latest_snapshot = None

        partition = TopicPartition(
            self.config.state_topic,
            0,
        )

        try:
            low, high = consumer.get_watermark_offsets(
                partition,
                timeout=10,
                cached=False,
            )

            if low == high:
                return None

            consumer.assign(
                [
                    TopicPartition(
                        self.config.state_topic,
                        0,
                        low,
                    )
                ]
            )

            while True:
                message = consumer.poll(timeout=5)

                if message is None:
                    raise TimeoutError("Timeout while restoring state")

                if message.error():

                    if message.error().code() == KafkaError._PARTITION_EOF:
                        if message.offset() >= high:
                            break

                        continue

                    raise KafkaException(message.error())

                if message.offset() >= high:
                    break

                key = message.key()

                if (
                    key is not None
                    and key.decode("utf-8") == self.config.site_id
                ):
                    if message.value() is None:
                        latest_snapshot = None
                    else:
                        latest_snapshot = json.loads(message.value())

                if message.offset() + 1 >= high:
                    break

            if latest_snapshot is None:
                return None

            if latest_snapshot["schema_version"] != 1:
                raise ValueError("Unsupported snapshot schema")

            state = State.restore(latest_snapshot["state"])

            logger.info(
                "State restored: offset=%s, event_time=%s",
                state.next_offset,
                state.now,
            )

            return state

        finally:
            consumer.close()
