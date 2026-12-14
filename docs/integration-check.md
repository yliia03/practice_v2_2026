# День 15. Рефакторинг та інтеграційна перевірка програми

## 1. Розподіл відповідальностей між модулями та відокремлення від SQLite
У системі управління паркувальними місцями (practice_v2) реалізовано чіткий поділ відповідальностей між шарами:
- models.py (TariffRule, ParkingSpot, Vehicle, ParkingSession) — моделі предметної області, базова валідація полів (validate(), normalize_plate()), переходи станів місця (reserve(), occupy(), release(), set_maintenance()) та життєвий цикл сесії (get_duration_minutes(), complete(), cancel()).
- strategies.py (TariffStrategy, HourlyStandardStrategy, MinimumFirstHourStrategy, DiscountedRateStrategy, TariffCalculator) — реалізація поведінкового патерна Strategy для розрахунку вартості паркування за різними правилами.
- services.py (ParkingService) — сценарії роботи застосунку, валідація користувацького вводу (_read_int, _read_float, _read_non_empty, _confirm_action), підбір і виклик стратегії розрахунку (_resolve_strategy_for_tariff, calculate_fee_with_strategy, set_tariff_strategy), а також обробка винятків (ValueError, sqlite3.IntegrityError, sqlite3.Error).
- database.py (DatabaseManager, ALLOWED_SPOT_TRANSITIONS) — робота з SQLite (get_connection, init_db, PRAGMA foreign_keys = ON), CRUD-операції, пошук/фільтрація/сортування (search_and_filter_spots) та атомарні транзакції (start_parking_session_tx, finish_parking_session_tx, cancel_parking_session_tx, change_spot_status_tx).
- main.py — консольне меню та запуск основного циклу взаємодії з користувачем.

Перевірка відокремлення бізнес-логіки від SQLite:
- Усі SQL-запити, параметризація (?), керування з'єднанням і транзакції (BEGIN, COMMIT, ROLLBACK) зосереджені виключно в DatabaseManager (database.py).
- Класи моделей у models.py та стратегії у strategies.py не містять SQL-запитів і не залежать від модуля sqlite3.
- ParkingService взаємодіє з базою даних через методи DatabaseManager, не формуючи «сирі» SQL-рядки у сервісному шарі.

## 2. Виконані рефакторинги та покращення (3 пункти)
1. Узгодження розрахунку вартості через патерн Strategy у сервісному шарі: у ParkingService (services.py) підключено TariffCalculator і методи _resolve_strategy_for_tariff та calculate_fee_with_strategy, щоб розрахунок за стратегіями працював узгоджено із завершенням сесії.
2. Упорядкування та єдиний підхід до валідації й обробки помилок: у ParkingService збережено єдині хелпери читання/перевірки вводу та послідовну обробку ValueError, sqlite3.IntegrityError і sqlite3.Error, що усуває дублювання та підвищує читабельність коду.
3. Узгодження сутностей, транзакцій і переходів станів між модулями: перевірено узгодженість назв класів, методів і полів між models.py, strategies.py, services.py та database.py, а також збережено цілісність правил переходів станів місць (ALLOWED_SPOT_TRANSITIONS).

## 3. Інтеграційна перевірка наскрізних сценаріїв (3 сценарії)
- Сценарій 1 (Підготовка довідників і сутностей): створення тарифного правила (add_tariff), додавання паркувального місця (add_parking_spot) з перевіркою існування тарифу та реєстрація автомобіля (register_vehicle). Результат: записи коректно зберігаються у SQLite, обмеження UNIQUE, CHECK та FOREIGN KEY працюють.
- Сценарій 2 (Повний цикл сесії паркування та розрахунок вартості): старт активної сесії (start_parking_session / start_parking_session_tx) переводить місце у стан occupied, а завершення (finish_parking_session / finish_parking_session_tx) обчислює тривалість і вартість, переводить сесію у completed і повертає місце у стан free. Спроба повторно завершити вже завершену сесію коректно відхиляється.
- Сценарій 3 (Пошук, фільтрація, сортування та керування станами місць): перевірка вибірки через search_and_filter_spots (пошук за кодом/зоною, фільтр за зоною/статусом, сортування ASC/DESC) та зміна стану місця (manage_spot_status / change_spot_status_tx) із контролем ALLOWED_SPOT_TRANSITIONS і блокуванням звільнення місця за наявності активної сесії.

## 4. Оновлена UML Class Diagram

```mermaid
classDiagram
    class TariffRule {
        +int id
        +str name
        +float hourly_rate
        +int min_minutes
        +str description
        +validate() bool
        +calculate_cost(duration_minutes: int) float
        +to_dict() dict
    }

    class ParkingSpot {
        +int id
        +str spot_code
        +str zone
        +int tariff_id
        +str status
        +is_available() bool
        +reserve() void
        +occupy() void
        +release() void
        +set_maintenance(enabled: bool) void
    }

    class Vehicle {
        +int id
        +str plate_number
        +str model
        +str owner_contact
        +normalize_plate() str
        +validate() bool
        +to_dict() dict
    }

    class ParkingSession {
        +int id
        +int spot_id
        +int vehicle_id
        +datetime start_time
        +datetime end_time
        +float total_cost
        +str status
        +get_duration_minutes(current_time: datetime) int
        +complete(end_time: datetime, tariff: TariffRule) float
        +cancel() void
    }

    class TariffStrategy {
        <<interface>>
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }

    class HourlyStandardStrategy {
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }

    class MinimumFirstHourStrategy {
        -int min_minutes
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }

    class DiscountedRateStrategy {
        -float discount_percent
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }

    class TariffCalculator {
        -TariffStrategy _strategy
        +set_strategy(strategy: TariffStrategy) void
        +calculate(duration_minutes: int, hourly_rate: float) float
    }

    class DatabaseManager {
        +Path db_path
        +init_db() void
        +search_and_filter_spots(...) list~ParkingSpot~
        +start_parking_session_tx(session: ParkingSession) ParkingSession
        +finish_parking_session_tx(session_id: int, end_time: datetime) tuple
        +cancel_parking_session_tx(session_id: int) ParkingSession
        +change_spot_status_tx(spot_id: int, target_status: str) ParkingSpot
    }

    class ParkingService {
        +DatabaseManager db
        +TariffCalculator tariff_calculator
        +set_tariff_strategy(strategy: TariffStrategy) void
        +calculate_fee_with_strategy(...) float
        +start_parking_session() void
        +finish_parking_session() void
        +manage_spot_status() void
        +search_filter_sort_spots() void
    }

    TariffStrategy <|.. HourlyStandardStrategy
    TariffStrategy <|.. MinimumFirstHourStrategy
    TariffStrategy <|.. DiscountedRateStrategy
    TariffCalculator o-- TariffStrategy
    ParkingService --> TariffCalculator
    ParkingService --> DatabaseManager
    DatabaseManager ..> TariffRule
    DatabaseManager ..> ParkingSpot
    DatabaseManager ..> Vehicle
    DatabaseManager ..> ParkingSession


## 5. Підсумок перевірки
Раніше реалізована функціональність (CRUD, транзакції, статуси місць, пошук/
фільтрація/сортування та розрахунок вартості) збережена, модулі працюють 
узгоджено, критичних регресій не виявлено.

