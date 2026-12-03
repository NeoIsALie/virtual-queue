## Структура проекта
На всё затрачено часа 4.

```text
.
├── docker-compose.yaml
├── Dockerfile
├── requirements.txt
├── site.json
├── ARCHITECTURE.md
├── README.md
├── tests/
└── vq/
    ├── domain/           # Бизнес-логика, FSM, очереди и рекомендации
    ├── kafka_processor/  # Kafka consumer, транзакции, восстановление
    └── simulator/        # Симуляция движения и генерация телеметрии
```

Архитектурные решения описаны в [ARCHITECTURE.md](ARCHITECTURE.md).

## Запуск

### Требования

Установленные Docker и Docker Compose v2. Все команды выполняются из корневой директории проекта.

Проверка конфигурации и запуск:

```bash
docker compose config
docker compose up --build -d
```

### Сервисы

| Сервис | Назначение |
| --- | --- |
| `kafka` | Брокер сообщений |
| `kafka-init` | Создание топиков при запуске |
| `processor` | Обработка телеметрии и расчёт очередей |
| `simulator` | Генерация телеметрии |
| `kafka-ui` | Веб-интерфейс Kafka |

```bash
docker compose ps -a
docker compose logs -f processor simulator
```

`kafka-init` должен завершиться с кодом 0, остальные сервисы — продолжать работу.

Kafka UI: http://localhost:8080.

## Kafka-топики

| Топик | Ключ | Назначение |
| --- | --- | --- |
| `telemetry.v1` | `unit_uuid` | Входная телеметрия |
| `queue.v1` | `station_uuid` | Рассчитанные очереди |
| `decision.v1` | `unit_uuid` | Рекомендации и отказы |
| `state.v1` | `site_id` | Снимки состояния процессора |
| `telemetry.dlq.v1` | Ключ входного сообщения | Некорректные сообщения |

Проверка списка топиков:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server kafka:29092 --list
```

Просмотр результатов (только зафиксированные транзакции):

```bash
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server kafka:29092 --topic queue.v1 --from-beginning \
  --consumer-property isolation.level=read_committed
```

Просмотр рекомендаций: 

```bash
docker compose exec kafka /opt/kafka/bin/kafka-console-consumer.sh \
  --bootstrap-server kafka:29092 --topic decision.v1 --from-beginning \
  --consumer-property isolation.level=read_committed

```

## Конфигурация

`site.json` содержит координаты четырёх станций и точки разгрузки, закрепление 40 машин за станциями и параметры расчёта. Расчётное занятие станции — 230 секунд (200 секунд обслуживания и 30 секунд манёвра), скорость — 10 м/с, горизонт очереди — 1800 секунд.

Параметры симулятора задаются в `docker-compose.yaml`:

| Переменная | Значение по умолчанию |
| --- | --- |
| `SIM_SEED` | 42 |
| `SIM_SPEED_FACTOR` | 1 |
| `SIM_DUPLICATE_PROBABILITY` | 0.02 |
| `SIM_DELAY_PROBABILITY` | 0.05 |
| `SIM_MAX_DELAY_SECONDS` | 60 |

Для ускорения симуляции установите `SIM_SPEED_FACTOR: 10` и пересоздайте сервис. Симулятор не сохраняет собственное физическое состояние между запусками; для независимого эксперимента используйте чистое окружение.

## Тестирование

Требуется Python 3.12. Создайте виртуальное окружение и установите зависимости:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install pytest
```

Запуск всех тестов:

```bash
python -m pytest tests/ -v
```

| Файл | Проверки |
| --- | --- |
| `test_occupancy.py` | Занятие и освобождение станции |
| `test_queue.py` | Порядок очереди, ETA и ожидание |
| `test_decision.py` | Выбор станции и порог выигрыша |
| `test_event_order.py` | Дубли и запоздавшие события |
| `test_fsm.py` | Переходы состояний машин |
| `test_boundaries.py` | Граничные значения |
| `test_state_recovery.py` | Сериализация и восстановление состояния |


Доменным тестам не нужен работающий брокер.

## Проверка восстановления процессора

При работающем симуляторе проверьте состояние consumer group:

```bash
docker compose exec kafka /opt/kafka/bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka:29092 --describe --group site-processor-v1
```

Остановите только процессор, затем запустите его снова:

```bash
docker compose stop processor
docker compose start processor
docker compose logs -f processor
```

Ожидается восстановление снимка из `state.v1` и продолжение обработки с зафиксированного offset. Повторно проверьте consumer group: накопившийся lag должен уменьшаться. Для проверки аварийного завершения можно выполнить `docker compose kill -s SIGKILL processor`, затем `docker compose up -d processor`.

Проверяйте отсутствие повторной публикации уже зафиксированных решений при штатном восстановлении с помощью `read_committed`. Фактическое время восстановления следует измерить при запуске; оно не установлено доменными тестами.

## Пересборка и остановка

Пересборка без кеша с сохранением данных Kafka:

```bash
docker compose down
docker compose build --no-cache
docker compose up -d --force-recreate
```

Остановка с сохранением данных:

```bash
docker compose down
```

Полный сброс окружения:

```bash
docker compose down -v --remove-orphans
docker compose up --build -d
```

**Внимание:** `-v` удаляет том Kafka, все топики, сообщения, offsets и сохранённое состояние. При следующем запуске топики создаются заново.

## Ограничения

Окружение предназначено для локальной демонстрации: один брокер, одна входная партиция и один активный процессор площадки. Репликация брокера и production-настройки безопасности не предусмотрены.
