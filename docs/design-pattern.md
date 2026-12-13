# День 14. Застосування патерна проєктування — Strategy

## 1. Аналіз структури застосунку та задача
Система управління паркувальними місцями (practice_v2) має чіткий поділ на модулі:
- database.py (DatabaseManager) — робота з SQLite, таблицями місць, тарифів і сесій, а також пошук, фільтрація та сортування;
- services.py (ParkingService) — бізнес-логіка роботи з місцями, станами (free, reserved, occupied, maintenance), тарифами та розрахунком вартості сесії;
- main.py — консольний інтерфейс і взаємодія з користувачем;
- strategies.py — реалізація стратегій тарифікації та контексту розрахунку вартості.

Задача: під час завершення сесії паркування необхідно обчислювати вартість перебування автомобіля відповідно до правил тарифікації (стандартний погодинний розрахунок, мінімальний час оплати або знижковий тариф). Використання розгалужених умов безпосередньо в сервісі ускладнює підтримку та додавання нових правил.

## 2. Обраний патерн та обґрунтування вибору
Обрано поведінковий патерн Strategy (Стратегія).

Обґрунтування вибору:
- інкапсулює кожне правило розрахунку вартості в окремому класі зі спільним інтерфейсом;
- дозволяє змінювати або підбирати стратегію підрахунку без переписування логіки роботи з БД чи станами паркувальних місць;
- відповідає принципу відкритості/закритості (OCP): нові тарифні правила додаються створенням нових класів стратегій без зміни існуючого коду;
- спрощує незалежну перевірку кожного алгоритму на однакових вхідних даних.

## 3. Призначення патерна та учасники
Призначення Strategy — визначити сімейство алгоритмів, обгорнути кожен із них у спільний інтерфейс і забезпечити їх взаємозамінність незалежно від клієнта.

Учасники у проєкті:
- Strategy (TariffStrategy) — абстрактний базовий клас із методом calculate_cost(duration_minutes, hourly_rate).
- ConcreteStrategy (HourlyStandardStrategy, MinimumFirstHourStrategy, DiscountedRateStrategy) — конкретні алгоритми розрахунку вартості сесії паркування.
- Context (TariffCalculator) — зберігає активну стратегію, дозволяє змінювати її через set_strategy(...) та обчислює суму через calculate(...).
- Client (ParkingService) — використовує TariffCalculator у бізнес-логіці розрахунку вартості сесії та підбирає стратегію під тарифне правило.

## 4. UML-діаграма учасників

classDiagram
    class TariffStrategy {
        <<interface>>
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }
    class HourlyStandardStrategy {
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }
    class MinimumFirstHourStrategy {
        -min_minutes: int
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }
    class DiscountedRateStrategy {
        -discount_percent: float
        +calculate_cost(duration_minutes: int, hourly_rate: float) float
    }
    class TariffCalculator {
        -strategy: TariffStrategy
        +set_strategy(strategy: TariffStrategy) void
        +calculate(duration_minutes: int, hourly_rate: float) float
    }
    class ParkingService {
        -tariff_calculator: TariffCalculator
        +set_tariff_strategy(strategy: TariffStrategy) void
        +calculate_fee_with_strategy(duration_minutes: int, hourly_rate: float, tariff: TariffRule | None) float
    }

    TariffStrategy <|.. HourlyStandardStrategy
    TariffStrategy <|.. MinimumFirstHourStrategy
    TariffStrategy <|.. DiscountedRateStrategy
    TariffCalculator o-- TariffStrategy
    ParkingService --> TariffCalculator


## 5. Вплив на архітектуру та перевірка працездатності
Вплив на архітектуру:
- логіка розрахунку оплати винесена в окремий модуль strategies.py і не змішується з SQL-запитами в database.py чи логікою консольного меню в main.py;
- ParkingService працює через єдиний інтерфейс стратегій, тож додавання нових тарифів не порушує керування станами місць (free, reserved, occupied, maintenance) та пошук/фільтрацію/сортування.

Перевірка працездатності:
- після інтеграції патерна перевірено основні функції застосунку (перегляд даних, робота з місцями, тарифами та сесіями, пошук/фільтрація/сортування) — основна функціональність працює коректно.