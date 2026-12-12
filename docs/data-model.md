# Проєктування структури даних (UML Class Diagram та ER-модель)

Варіант № 02: Система управління паркувальними місцями

Рівень складності: 10–12 балів



## 1. Класи предметної області

### 1.1. Клас TariffRule (Тарифне правило)

Описує умови тарифікації паркувального місця.

* Атрибути:
* id: int — унікальний ідентифікатор тарифу
* name: str — назва тарифу (наприклад, Стандартний, Критий, VIP)
* hourly_rate: float — погодинна ставка у гривнях (> 0)
* min_minutes: int — мінімальний оплачуваний час у хвилинах (≥ 0)
* description: str — короткий опис умов тарифу


* Методи:
* calculate_cost(duration_minutes: int) -> float — обчислює вартість паркування з урахуванням мінімального часу та погодинної ставки
* validate() -> bool — перевіряє коректність назви, ставки та мінімального часу
* to_dict() -> dict — повертає дані тарифу у вигляді словника



### 1.2. Клас ParkingSpot (Паркувальне місце)

Описує окреме місце на паркінгу та його поточний стан.

* Атрибути:
* id: int — унікальний ідентифікатор місця
* spot_code: str — унікальний код місця (наприклад, A-01)
* zone: str — зона або сектор паркінгу
* tariff_id: int — ідентифікатор прив'язаного тарифу
* status: str — поточний статус (free, occupied, maintenance)


* Методи:
* is_available() -> bool — повертає True, якщо статус місця free
* occupy() -> None — переводить місце зі статусу free у occupied
* release() -> None — переводить місце зі статусу occupied у free
* set_maintenance(enabled: bool) -> None — переводить вільне місце на обслуговування (maintenance) або повертає у free



### 1.3. Клас Vehicle (Автомобіль)

Описує транспортний засіб, зареєстрований у системі.

* Атрибути:
* id: int — унікальний ідентифікатор автомобіля
* plate_number: str — унікальний державний реєстраційний номер
* model: str — марка та модель автомобіля
* owner_contact: str — контактний телефон або ПІБ власника


* Методи:
* normalize_plate() -> str — приводить державний номер до єдиного формату (верхній регістр без зайвих пробілів)
* validate() -> bool — перевіряє заповненість обов'язкових полів
* to_dict() -> dict — повертає дані автомобіля у вигляді словника



### 1.4. Клас ParkingSession (Сесія паркування)

Описує факт перебування конкретного автомобіля на конкретному паркувальному місці.

* Атрибути:
* id: int — унікальний ідентифікатор сесії
* spot_id: int — ідентифікатор паркувального місця
* vehicle_id: int — ідентифікатор автомобіля
* start_time: datetime — дата та час початку паркування
* end_time: datetime | None — дата та час завершення паркування (None, доки сесія активна)
* total_cost: float — розрахована підсумкова вартість паркування
* status: str — статус сесії (active, completed, cancelled)


* Методи:
* get_duration_minutes(current_time: datetime | None = None) -> int — рахує тривалість стоянки у хвилинах
* complete(end_time: datetime, tariff: TariffRule) -> float — перевіряє час виїзду, розраховує вартість, закриває сесію (completed) та повертає суму
* cancel() -> None — скасовує активну сесію (cancelled)




## 2. Зв'язки між класами

1. TariffRule (1) — (0..*) ParkingSpot (асоціація): один тариф може застосовуватися до багатьох паркувальних місць, кожне паркувальне місце обов'язково має один активний тариф.
2. ParkingSpot (1) — (0..*) ParkingSession (асоціація): одне паркувальне місце з часом бере участь у багатьох сесіях паркування (але одночасно може мати лише одну сесію зі статусом active).
3. Vehicle (1) — (0..*) ParkingSession (асоціація): один автомобіль може мати історію з багатьох сесій паркування, але лише одну активну сесію в конкретний момент часу.
4. ParkingSession ..> TariffRule (залежність): під час завершення сесії метод complete() використовує об'єкт TariffRule для обчислення вартості стоянки.



## 3. Місце та спосіб зберігання об'єктів

Усі сутності системи зберігатимуться у локальній реляційній базі даних SQLite (файл parking.db) з увімкненою підтримкою зовнішніх ключів (PRAGMA foreign_keys = ON).

Між об'єктами в оперативній пам'яті Python та таблицями БД реалізується патерн репозиторію/DAO: дані зчитуються з таблиць SQLite у типізовані об'єкти класів (TariffRule, ParkingSpot, Vehicle, ParkingSession), обробляються з перевіркою бізнес-правил і зберігаються назад у БД.



## 4. Проєкт структури бази даних SQLite (4 таблиці)

### Таблиця tariffs

* id — INTEGER PRIMARY KEY AUTOINCREMENT (первинний ключ)
* name — TEXT NOT NULL UNIQUE
* hourly_rate — REAL NOT NULL CHECK (hourly_rate > 0)
* min_minutes — INTEGER NOT NULL DEFAULT 60 CHECK (min_minutes >= 0)
* description — TEXT

### Таблиця parking_spots

* id — INTEGER PRIMARY KEY AUTOINCREMENT (первинний ключ)
* spot_code — TEXT NOT NULL UNIQUE
* zone — TEXT NOT NULL
* tariff_id — INTEGER NOT NULL — зовнішній ключ FOREIGN KEY (tariff_id) REFERENCES tariffs(id) ON DELETE RESTRICT
* status — TEXT NOT NULL DEFAULT free CHECK (status IN (free, occupied, maintenance))

### Таблиця vehicles

* id — INTEGER PRIMARY KEY AUTOINCREMENT (первинний ключ)
* plate_number — TEXT NOT NULL UNIQUE
* model — TEXT NOT NULL
* owner_contact — TEXT NOT NULL

### Таблиця parking_sessions

* id — INTEGER PRIMARY KEY AUTOINCREMENT (первинний ключ)
* spot_id — INTEGER NOT NULL — зовнішній ключ FOREIGN KEY (spot_id) REFERENCES parking_spots(id) ON DELETE RESTRICT
* vehicle_id — INTEGER NOT NULL — зовнішній ключ FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE RESTRICT
* start_time — TEXT NOT NULL (формат ISO 8601 YYYY-MM-DD HH:MM:SS)
* end_time — TEXT (NULL для активної сесії)
* total_cost — REAL NOT NULL DEFAULT 0.0 CHECK (total_cost >= 0)
* status — TEXT NOT NULL DEFAULT active CHECK (status IN (active, completed, cancelled))