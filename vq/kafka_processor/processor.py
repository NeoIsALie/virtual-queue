import json
import logging
import os
import signal
from copy import deepcopy

from confluent_kafka import (
    Consumer,
    TopicPartition,
    OFFSET_INVALID,
    KafkaException,
)

from vq.domain.engines.processing_engine import ProcessingEngine
from vq.domain.schemas.state import State
from vq.kafka_processor.kafka_config import KafkaConfig
from vq.kafka_processor.state_store import KafkaStateStore
from vq.kafka_processor.transaction_manager import KafkaTransactionManager

logger = logging.getLogger(__name__)


class KafkaProcessor:
    def __init__(
        self,
        config: KafkaConfig,
        engine: ProcessingEngine,
    ):
        self.config = config
        self.engine = engine

        self.consumer = Consumer(config.consumer_config())

        self.state_store = KafkaStateStore(config)

        self.transactions: KafkaTransactionManager | None = None

        self.state: State | None = None

        self.running = False
        self.assigned = False

    def publish_invalid_message(self, message, error: Exception) -> None:
        key = message.key()
        value = message.value()

        payload = {
            "topic": message.topic(),
            "partition": message.partition(),
            "offset": message.offset(),
            "error": str(error),
            "value": (
                value.decode("utf-8", errors="replace")
                if value is not None
                else None
            ),
        }

        self.transactions.publish(
            topic=self.config.dlq_topic,
            key=key.decode("utf-8", errors="replace") if key else "unknown",
            payload=payload,
        )

    def restore_state(
        self,
        partition: TopicPartition,
    ) -> State:

        state = self.state_store.restore()

        committed = self.consumer.committed(
            [partition],
            timeout=10,
        )[0]

        committed_offset = committed.offset

        if committed_offset == OFFSET_INVALID:

            if state is not None:
                raise RuntimeError(
                    "Snapshot exists, but committed offset is missing"
                )

            low, _ = self.consumer.get_watermark_offsets(
                partition,
                timeout=10,
            )

            if low != 0:
                raise RuntimeError(
                    "Cannot initialize state: telemetry history was truncated"
                )

            state = self.engine.initial()
            state.next_offset = low

            return state

        if state is None:
            raise RuntimeError(
                "Committed offset exists, but snapshot is missing"
            )

        if state.next_offset != committed_offset:
            raise RuntimeError(
                f"State offset mismatch: "
                f"snapshot={state.next_offset}, "
                f"committed={committed_offset}"
            )

        return state

    def on_assign(
        self,
        consumer: Consumer,
        partitions: list[TopicPartition],
    ) -> None:

        if len(partitions) != 1:
            raise RuntimeError("Exactly one input partition is expected")

        partition = partitions[0]

        if partition.partition != 0:
            raise RuntimeError("Unexpected input partition")

        self.transactions = KafkaTransactionManager(
            config=self.config,
            consumer=self.consumer,
            state_store=self.state_store,
        )

        self.transactions.initialize()

        self.state = self.restore_state(partition)

        partition.offset = self.state.next_offset

        consumer.assign(partitions)

        self.assigned = True

        logger.info(
            "Partition assigned: %s:%s, offset=%s",
            partition.topic,
            partition.partition,
            partition.offset,
        )

    def on_revoke(
        self,
        consumer: Consumer,
        partitions: list[TopicPartition],
    ) -> None:

        self.assigned = False

        try:
            if self.transactions:
                self.transactions.abort()

        finally:
            self.state = None
            self.transactions = None

            consumer.unassign()

        logger.info(
            "Partitions revoked: %s",
            partitions,
        )

    def on_lost(
        self,
        consumer: Consumer,
        partitions: list[TopicPartition],
    ) -> None:

        self.assigned = False
        self.state = None

        try:
            if self.transactions:
                self.transactions.abort()

        finally:
            self.transactions = None
            consumer.unassign()

        logger.warning(
            "Partition ownership lost: %s",
            partitions,
        )

        def publish_invalid_message(
            self,
            message,
            error: Exception,
        ) -> None:

            key = (
                message.key().decode(
                    "utf-8",
                    errors="replace",
                )
                if message.key()
                else "unknown"
            )

            payload = {
                "topic": message.topic(),
                "partition": message.partition(),
                "offset": message.offset(),
                "error": str(error),
                "value": (
                    message.value().decode(
                        "utf-8",
                        errors="replace",
                    )
                    if message.value() is not None
                    else None
                ),
            }

            self.transactions.publish(
                topic=self.config.dlq_topic,
                key=key,
                payload=payload,
            )

    def process_message(
        self,
        message,
        state: State,
    ) -> None:

        try:
            event = json.loads(message.value())

            if not isinstance(event, dict):
                raise ValueError("Telemetry must be a JSON object")

            self.engine.validate(event)

            if message.key() != event["unit_uuid"].encode("utf-8"):
                raise ValueError("Kafka key does not match unit_uuid")

        except (
            ValueError,
            TypeError,
            KeyError,
            UnicodeDecodeError,
            OverflowError,
        ) as exc:

            self.publish_invalid_message(
                message,
                exc,
            )

            state.next_offset = message.offset() + 1

            return

        outputs = self.engine.process(
            state,
            event,
        )

        self.transactions.publish_outputs(outputs)

        state.next_offset = message.offset() + 1

    def process_batch(
        self,
        messages: list,
    ) -> None:

        if not messages:
            return

        if not self.assigned:
            return

        if self.state is None:
            raise RuntimeError("State is not initialized")

        if self.transactions is None:
            raise RuntimeError("Transaction manager is not initialized")

        working_state = deepcopy(self.state)

        commit_started = False

        self.transactions.begin()

        try:
            for message in messages:

                if message.error():
                    raise KafkaException(message.error())

                if message.offset() < working_state.next_offset:
                    continue

                self.process_message(
                    message,
                    working_state,
                )

            self.transactions.save_state(working_state)

            offsets = [
                TopicPartition(
                    self.config.telemetry_topic,
                    0,
                    working_state.next_offset,
                )
            ]

            self.transactions.send_offsets(offsets)

            commit_started = True

            self.transactions.commit()

        except KafkaException as exc:

            error = exc.args[0]

            if error.txn_requires_abort():
                self.transactions.abort()

            elif not commit_started and not error.fatal():
                self.transactions.abort()

            logger.exception("Kafka transaction failed")

            raise

        except Exception:

            if not commit_started:
                self.transactions.abort()

            logger.exception("Batch processing failed")

            raise

        self.state = working_state

        logger.debug(
            "Batch committed: messages=%s, offset=%s",
            len(messages),
            self.state.next_offset,
        )

    def run(self) -> None:

        self.running = True

        self.consumer.subscribe(
            topics=[self.config.telemetry_topic],
            on_assign=self.on_assign,
            on_revoke=self.on_revoke,
            on_lost=self.on_lost,
        )

        logger.info("Kafka processor started")

        try:
            while self.running:

                messages = self.consumer.consume(
                    num_messages=self.config.batch_size,
                    timeout=self.config.batch_timeout,
                )

                if not messages:
                    continue

                if not self.assigned:
                    continue

                self.process_batch(messages)

        except Exception:
            logger.exception("Processor terminated with error")
            raise

        finally:
            self.close()

    def stop(self) -> None:
        logger.info("Stopping processor")
        self.running = False

    def close(self) -> None:

        self.running = False

        try:
            self.consumer.close()

        finally:
            self.transactions = None
            self.state = None
            self.assigned = False

        logger.info("Processor stopped")


def main():

    logging.basicConfig(
        level=logging.INFO,
        format=("%(asctime)s " "%(levelname)s " "%(name)s " "%(message)s"),
    )

    with open("site.json", encoding="utf-8") as file:
        site_config = json.load(file)

    kafka_config = KafkaConfig(
        bootstrap_servers=os.getenv(
            "KAFKA_BOOTSTRAP_SERVERS",
            "kafka:29092",
        ),
        group_id=os.getenv(
            "KAFKA_GROUP_ID",
            "site-processor-v1",
        ),
        transactional_id=os.getenv(
            "KAFKA_TRANSACTIONAL_ID",
            "site-processor-site-1",
        ),
    )

    engine = ProcessingEngine(site_config)

    processor = KafkaProcessor(
        config=kafka_config,
        engine=engine,
    )

    def shutdown_handler(signum, frame):
        processor.stop()

    signal.signal(
        signal.SIGINT,
        shutdown_handler,
    )

    signal.signal(
        signal.SIGTERM,
        shutdown_handler,
    )

    processor.run()


if __name__ == "__main__":
    main()
