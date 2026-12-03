import json
import logging

from confluent_kafka import KafkaException, TopicPartition, Consumer, Producer

from vq.domain.schemas.state import State
from vq.kafka_processor.kafka_config import KafkaConfig
from vq.kafka_processor.state_store import KafkaStateStore

logger = logging.getLogger(__name__)


class KafkaTransactionManager:

    def __init__(
        self,
        config: KafkaConfig,
        consumer: Consumer,
        state_store: KafkaStateStore,
    ):
        self.config = config
        self.consumer = consumer
        self.state_store = state_store

        self.producer = Producer(config.producer_config())

        self.active = False

    def initialize(self) -> None:
        self.producer.init_transactions(timeout=60)

    def begin(self) -> None:
        self.producer.begin_transaction()
        self.active = True

    def publish(
        self,
        topic: str,
        key: str,
        payload: dict,
        headers: dict | None = None,
    ) -> None:

        value = json.dumps(
            payload,
            ensure_ascii=False,
        ).encode("utf-8")

        kafka_headers = [
            (k, str(v).encode("utf-8")) for k, v in (headers or {}).items()
        ]

        while True:
            try:
                self.producer.produce(
                    topic=topic,
                    key=key,
                    value=value,
                    headers=kafka_headers,
                )

                self.producer.poll(0)

                return

            except BufferError:
                self.producer.poll(0.1)

    def publish_outputs(self, outputs: list) -> None:

        for topic, key, payload, headers in outputs:
            self.publish(
                topic=topic,
                key=key,
                payload=payload,
                headers=headers,
            )

    def save_state(self, state: State) -> None:
        self.state_store.save(
            self.producer,
            state,
        )

    def send_offsets(
        self,
        offsets: list[TopicPartition],
    ) -> None:

        self.producer.send_offsets_to_transaction(
            offsets,
            self.consumer.consumer_group_metadata(),
            timeout=30,
        )

    def commit(self) -> None:

        while True:
            try:
                self.producer.commit_transaction(timeout=30)

                self.active = False
                return

            except KafkaException as exc:
                error = exc.args[0]

                if error.retriable():
                    logger.warning(
                        "Retrying transaction commit: %s",
                        error,
                    )
                    continue

                raise

    def abort(self) -> None:

        if not self.active:
            return

        while True:
            try:
                self.producer.abort_transaction(timeout=30)

                self.active = False
                return

            except KafkaException as exc:
                error = exc.args[0]

                if error.retriable():
                    continue

                raise
