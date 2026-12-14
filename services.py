from collections.abc import Callable
from datetime import datetime
import sqlite3
from typing import TypeVar

from database import ALLOWED_SPOT_TRANSITIONS, DatabaseManager
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle
from strategies import (
    DiscountedRateStrategy,
    HourlyStandardStrategy,
    MinimumFirstHourStrategy,
    TariffCalculator,
    TariffStrategy,
)

T = TypeVar("T")


class ParkingService:

    def __init__(
        self,
        db_manager: DatabaseManager | None = None,
        tariff_strategy: TariffStrategy | None = None,
    ) -> None:
        self.db = db_manager or DatabaseManager()
        self.tariff_calculator = TariffCalculator(
            tariff_strategy or HourlyStandardStrategy()
        )

    def set_tariff_strategy(self, strategy: TariffStrategy) -> None:
        self.tariff_calculator.set_strategy(strategy)

    def _resolve_strategy_for_tariff(self, tariff: TariffRule | None) -> TariffStrategy:
        if tariff is None:
            return HourlyStandardStrategy()

        name_lower = (tariff.name or "").lower()
        desc_lower = (tariff.description or "").lower()

        if "знижк" in name_lower or "пільг" in name_lower or "знижк" in desc_lower or "пільг" in desc_lower:
            return DiscountedRateStrategy(discount_percent=20.0)

        if tariff.min_minutes and tariff.min_minutes > 0:
            return MinimumFirstHourStrategy(min_minutes=tariff.min_minutes)

        return HourlyStandardStrategy()

    def calculate_fee_with_strategy(
        self,
        duration_minutes: int,
        hourly_rate: float,
        tariff: TariffRule | None = None,
    ) -> float:
        strategy = self._resolve_strategy_for_tariff(tariff)
        self.set_tariff_strategy(strategy)
        return self.tariff_calculator.calculate(duration_minutes, hourly_rate)

    @staticmethod
    def _normalize_query_text(text: str) -> str:
        translit_map = str.maketrans({
            "a": "а",
            "c": "с",
            "e": "е",
            "h": "н",
            "i": "і",
            "k": "к",
            "m": "м",
            "o": "о",
            "p": "р",
            "t": "т",
            "x": "х",
        })
        return " ".join(text.strip().lower().translate(translit_map).split())

    def _execute_db_operation(
        self,
        action: Callable[[], T],
        *,
        error_prefix: str = "Помилка",
        integrity_message: str | None = None,
    ) -> T | None:
        try:
            return action()
        except ValueError as err:
            print(f"{error_prefix}: {err}")
        except sqlite3.IntegrityError as err:
            details = integrity_message or str(err)
            print(f"Помилка обмеження SQLite: {details}")
        except sqlite3.Error as err:
            print(f"Помилка бази даних SQLite: {err}")
        return None

    def _read_int(self, prompt: str, min_value: int | None = None, max_value: int | None = None) -> int | None:
        raw = input(prompt).strip()
        if not raw:
            print("Помилка валідації: поле не може бути порожнім. Очікується ціле число.")
            return None
        try:
            value = int(raw)
        except ValueError:
            print(f"Помилка валідації: '{raw}' не є коректним цілим числом.")
            return None

        if min_value is not None and value < min_value:
            print(f"Помилка діапазону: значення має бути не меншим за {min_value}.")
            return None
        if max_value is not None and value > max_value:
            print(f"Помилка діапазону: значення має бути не більшим за {max_value}.")
            return None
        return value

    def _read_optional_int(
        self,
        prompt: str,
        default: int,
        min_value: int | None = None,
        max_value: int | None = None,
    ) -> int | None:
        raw = input(prompt).strip()
        if not raw:
            return default
        try:
            value = int(raw)
        except ValueError:
            print("Помилка валідації: очікується коректне ціле число.")
            return None

        if min_value is not None and value < min_value:
            print(f"Помилка діапазону: значення має бути не меншим за {min_value}.")
            return None
        if max_value is not None and value > max_value:
            print(f"Помилка діапазону: значення має бути не більшим за {max_value}.")
            return None
        return value

    def _read_float(
        self,
        prompt: str,
        min_value: float | None = None,
        max_value: float | None = None,
    ) -> float | None:
        raw = input(prompt).strip().replace(",", ".")
        if not raw:
            print("Помилка валідації: числове поле не може бути порожнім.")
            return None
        try:
            value = float(raw)
        except ValueError:
            print(f"Помилка валідації: '{raw}' не є коректним числом.")
            return None

        if min_value is not None and value < min_value:
            print(f"Помилка діапазону: значення має бути не меншим за {min_value}.")
            return None
        if max_value is not None and value > max_value:
            print(f"Помилка діапазону: значення має бути не більшим за {max_value}.")
            return None
        return value

    def _read_optional_float(
        self,
        prompt: str,
        default: float,
        min_value: float | None = None,
        max_value: float | None = None,
    ) -> float | None:
        raw = input(prompt).strip().replace(",", ".")
        if not raw:
            return default
        try:
            value = float(raw)
        except ValueError:
            print("Помилка валідації: очікується коректне числове значення.")
            return None

        if min_value is not None and value < min_value:
            print(f"Помилка діапазону: значення має бути не меншим за {min_value}.")
            return None
        if max_value is not None and value > max_value:
            print(f"Помилка діапазону: значення має бути не більшим за {max_value}.")
            return None
        return value

    def _read_non_empty(self, prompt: str, max_length: int = 120) -> str | None:
        value = input(prompt).strip()
        if not value:
            print("Помилка валідації: значення не може бути порожнім.")
            return None
        if len(value) > max_length:
            print(f"Помилка валідації: перевищено максимальну довжину ({max_length} символів).")
            return None
        return value

    def _confirm_action(self, prompt: str) -> bool:
        answer = input(f"{prompt} (y/n): ").strip().lower()
        return answer in ("y", "yes", "так", "т")

    def add_tariff(self) -> None:
        print("\n--- Додавання тарифного правила ---")
        name = self._read_non_empty("Назва тарифу: ", max_length=60)
        if name is None:
            return

        hourly_rate = self._read_float("Погодинна ставка (грн, > 0 та <= 10000): ", min_value=0.01, max_value=10000.0)
        if hourly_rate is None:
            return

        min_minutes = self._read_int("Мінімальний час (хв, 0..1440): ", min_value=0, max_value=1440)
        if min_minutes is None:
            return

        description = input("Опис тарифу (необов'язково): ").strip()
        tariff = TariffRule(
            id=0,
            name=name,
            hourly_rate=hourly_rate,
            min_minutes=min_minutes,
            description=description,
        )
        if not tariff.validate():
            print("Помилка валідації: перевірте параметри тарифу.")
            return

        saved = self._execute_db_operation(
            lambda: self.db.insert_tariff(tariff),
            integrity_message=f"тариф '{name}' уже існує або порушено умову.",
        )
        if saved is not None:
            print(f"Тариф додано: {saved}")

    def add_parking_spot(self) -> None:
        print("\n--- Додавання паркувального місця ---")
        tariffs = self.db.get_all_tariffs()
        if not tariffs:
            print("Відмова: спочатку додайте хоча б одне тарифне правило (пункт 1).")
            return

        print("Доступні тарифи:")
        for t in tariffs:
            print(f"  ID {t.id}: {t.name} ({t.hourly_rate:.2f} грн/год)")

        spot_code = self._read_non_empty("Код місця (напр. A-01): ", max_length=20)
        if spot_code is None:
            return
        zone = self._read_non_empty("Зона / сектор: ", max_length=50)
        if zone is None:
            return
        tariff_id = self._read_int("ID тарифного правила: ", min_value=1)
        if tariff_id is None:
            return

        if self.db.get_tariff_by_id(tariff_id) is None:
            print(f"Відмова: тариф з ID {tariff_id} не знайдено.")
            return

        spot = ParkingSpot(id=0, spot_code=spot_code, zone=zone, tariff_id=tariff_id, status="free")
        saved = self._execute_db_operation(
            lambda: self.db.insert_spot(spot),
            integrity_message=f"місце з кодом '{spot.spot_code}' уже існує або порушено зв'язок.",
        )
        if saved is not None:
            print(f"Паркувальне місце додано: {saved}")

    def register_vehicle(self) -> None:
        print("\n--- Реєстрація автомобіля ---")
        plate_number = self._read_non_empty("Державний номер: ", max_length=20)
        if plate_number is None:
            return
        model = self._read_non_empty("Марка та модель: ", max_length=60)
        if model is None:
            return
        owner_contact = self._read_non_empty("Контакт власника: ", max_length=60)
        if owner_contact is None:
            return

        vehicle = Vehicle(
            id=0,
            plate_number=plate_number,
            model=model,
            owner_contact=owner_contact,
        )
        if not vehicle.validate():
            print("Помилка валідації: усі поля автомобіля є обов'язковими.")
            return

        saved = self._execute_db_operation(
            lambda: self.db.insert_vehicle(vehicle),
            integrity_message=f"автомобіль з номером '{vehicle.plate_number}' уже зареєстровано.",
        )
        if saved is not None:
            print(f"Автомобіль зареєстровано: {saved}")

    def list_spots_and_sessions(self) -> None:
        print("\n--- Перегляд даних системи ---")
        tariffs = self.db.get_all_tariffs()
        spots = self.db.get_all_spots()
        vehicles = self.db.get_all_vehicles()
        sessions = self.db.get_all_sessions()

        print("\nТарифні правила:")
        if not tariffs:
            print("  Список тарифів порожній.")
        else:
            for t in tariffs:
                print(f"  {t}")

        print("\nПаркувальні місця:")
        if not spots:
            print("  Список паркувальних місць порожній.")
        else:
            for s in spots:
                print(f"  {s}")

        print("\nЗареєстровані автомобілі:")
        if not vehicles:
            print("  Список автомобілів порожній.")
        else:
            for v in vehicles:
                print(f"  {v}")

        print("\nІсторія та список сесій паркування:")
        if not sessions:
            print("  Список сесій паркування порожній.")
        else:
            for sess in sessions:
                print(f"  {sess}")

    def search_filter_sort_spots(self) -> None:
        print("\n--- Пошук, фільтрація та сортування паркувальних місць ---")
        search_text = input("Пошук за кодом або зоною (Enter — пропустити): ").strip() or None
        zone = input("Фільтр за зоною (Enter — пропустити): ").strip() or None

        print("\nФільтр за статусом:")
        print("0. Усі статуси")
        print("1. free")
        print("2. reserved")
        print("3. occupied")
        print("4. maintenance")
        status_choice = input("Оберіть статус [0]: ").strip() or "0"
        status_map = {
            "0": None,
            "1": "free",
            "2": "reserved",
            "3": "occupied",
            "4": "maintenance",
        }
        if status_choice not in status_map:
            print("Помилка валідації: оберіть коректний пункт статусу (0-4).")
            return
        status = status_map[status_choice]

        print("\nПоле сортування:")
        print("1. id")
        print("2. spot_code (код місця)")
        print("3. zone (зона)")
        print("4. status (статус)")
        print("5. tariff_id (ID тарифу)")
        sort_choice = input("Оберіть поле сортування [1]: ").strip() or "1"
        sort_map = {
            "1": "id",
            "2": "spot_code",
            "3": "zone",
            "4": "status",
            "5": "tariff_id",
        }
        if sort_choice not in sort_map:
            print("Помилка валідації: оберіть коректне поле сортування (1-5).")
            return
        sort_by = sort_map[sort_choice]

        order_choice = input("Напрямок сортування (1 — за зростанням ASC, 2 — за спаданням DESC) [1]: ").strip() or "1"
        if order_choice not in ("1", "2"):
            print("Помилка валідації: оберіть 1 (ASC) або 2 (DESC).")
            return
        descending = order_choice == "2"

        results = self._execute_db_operation(
            lambda: self.db.search_and_filter_spots(
                search_text=None,
                zone=None,
                status=status,
                sort_by=sort_by,
                descending=descending,
            ),
            error_prefix="Помилка пошуку",
        )
        if results is None:
            return

        if search_text:
            q = self._normalize_query_text(search_text)
            results = [
                spot for spot in results
                if q in self._normalize_query_text(spot.spot_code)
                or q in self._normalize_query_text(spot.zone)
            ]

        if zone:
            z = self._normalize_query_text(zone)
            results = [
                spot for spot in results
                if z in self._normalize_query_text(spot.zone)
            ]

        if not results:
            print("\nЗбігів за заданими умовами пошуку та фільтрації не знайдено.")
            return

        print(f"\nЗнайдено записів: {len(results)}")
        for spot in results:
            print(f"  {spot}")

    def start_parking_session(self) -> None:
        print("\n--- Початок сесії паркування ---")
        spots = self.db.get_all_spots()
        vehicles = self.db.get_all_vehicles()

        if not spots:
            print("Відмова: немає паркувальних місць. Спочатку додайте місце (пункт 2).")
            return
        if not vehicles:
            print("Відмова: немає зареєстрованих автомобілів. Спочатку зареєструйте авто (пункт 3).")
            return

        print("Паркувальні місця:")
        for s in spots:
            print(f"  ID {s.id}: код={s.spot_code}, зона={s.zone}, тариф_ID={s.tariff_id}, статус={s.status}")

        print("\nЗареєстровані автомобілі:")
        for v in vehicles:
            print(f"  ID {v.id}: номер={v.plate_number}, модель={v.model}, контакт={v.owner_contact}")

        spot_id = self._read_int("\nВведіть ID паркувального місця: ", min_value=1)
        if spot_id is None:
            return
        vehicle_id = self._read_int("Введіть ID автомобіля: ", min_value=1)
        if vehicle_id is None:
            return

        spot = self.db.get_spot_by_id(spot_id)
        if spot is None:
            print(f"Відмова: паркувальне місце з ID {spot_id} не знайдено.")
            return

        vehicle = self.db.get_vehicle_by_id(vehicle_id)
        if vehicle is None:
            print(f"Відмова: автомобіль з ID {vehicle_id} не знайдено.")
            return

        if spot.status not in ("free", "reserved"):
            print(f"Відмова: місце {spot.spot_code} недоступне для початку сесії (статус: {spot.status}).")
            return

        if self.db.has_active_session_for_spot(spot.id):
            print(f"Відмова: для місця {spot.spot_code} уже існує активна сесія.")
            return

        if self.db.has_active_session_for_vehicle(vehicle.id):
            print(f"Відмова: автомобіль {vehicle.plate_number} уже перебуває в активній сесії паркування.")
            return

        new_session = ParkingSession(
            id=0,
            spot_id=spot.id,
            vehicle_id=vehicle.id,
            start_time=datetime.now(),
            end_time=None,
            total_cost=0.0,
            status="active",
        )

        created = self._execute_db_operation(
            lambda: self.db.start_parking_session_tx(new_session),
            error_prefix="Відмова",
        )
        if created is not None:
            updated_spot = self.db.get_spot_by_id(spot.id)
            print("Сесію паркування успішно розпочато!")
            print(f"  Сесія: {created}")
            print(f"  Авто: {vehicle.plate_number} ({vehicle.model})")
            print(f"  Оновлене місце: {updated_spot}")

    def finish_parking_session(self) -> None:
        print("\n--- Завершення або скасування сесії паркування ---")
        sessions = self.db.get_all_sessions()
        if not sessions:
            print("У базі даних немає сесій паркування.")
            return

        print("Усі сесії паркування:")
        for sess in sessions:
            print(
                f"  ID {sess.id}: місце_ID={sess.spot_id}, авто_ID={sess.vehicle_id}, "
                f"початок={sess.start_time}, кінець={sess.end_time}, сума={sess.total_cost:.2f}, статус={sess.status}"
            )

        print("\n1. Завершити активну сесію та розрахувати вартість")
        print("2. Скасувати активну сесію")
        mode = input("Оберіть дію: ").strip()
        if mode not in ("1", "2"):
            print("Помилка вибору: оберіть дію 1 або 2.")
            return

        session_id = self._read_int("Введіть ID сесії: ", min_value=1)
        if session_id is None:
            return

        existing = self.db.get_session_by_id(session_id)
        if existing is None:
            print(f"Відмова: сесію з ID {session_id} не знайдено.")
            return

        if existing.status != "active":
            print(
                f"Відмова: операцію неможливо виконати, оскільки сесія з ID {session_id} "
                f"уже має статус '{existing.status}'."
            )
            return

        if mode == "1":
            end_dt = datetime.now()
            spot = self.db.get_spot_by_id(existing.spot_id)
            tariff = self.db.get_tariff_by_id(spot.tariff_id) if spot else None
            start_dt = existing.start_time or end_dt
            if end_dt < start_dt:
                print("Відмова: час завершення не може бути раніше часу початку сесії.")
                return

            elapsed_min = int(max(0.0, (end_dt - start_dt).total_seconds()) // 60)
            strategy_cost = (
                self.calculate_fee_with_strategy(elapsed_min, tariff.hourly_rate, tariff)
                if tariff is not None
                else 0.0
            )

            result = self._execute_db_operation(
                lambda: self.db.finish_parking_session_tx(session_id, end_time=end_dt),
                error_prefix="Відмова",
            )
            if result is not None:
                completed_session, elapsed_min, db_cost = result
                freed_spot = self.db.get_spot_by_id(completed_session.spot_id)
                print("Сесію паркування успішно завершено!")
                print(
                    f"  Тривалість: {elapsed_min} хв | Вартість (БД): {db_cost:.2f} грн | "
                    f"Стратегія ({type(self.tariff_calculator._strategy).__name__}): {strategy_cost:.2f} грн"
                )
                print(f"  Оновлена сесія: {completed_session}")
                print(f"  Оновлене місце: {freed_spot}")
        else:
            if not self._confirm_action(f"Підтвердити скасування активної сесії ID {session_id}?"):
                print("Скасування відхилено користувачем.")
                return

            cancelled_session = self._execute_db_operation(
                lambda: self.db.cancel_parking_session_tx(session_id),
                error_prefix="Відмова",
            )
            if cancelled_session is not None:
                freed_spot = self.db.get_spot_by_id(cancelled_session.spot_id)
                print("Активну сесію скасовано (вартість 0.00 грн).")
                print(f"  Оновлена сесія: {cancelled_session}")
                print(f"  Оновлене місце: {freed_spot}")

    def manage_spot_status(self) -> None:
        print("\n--- Керування станами паркувального місця ---")
        spots = self.db.get_all_spots()
        if not spots:
            print("Список паркувальних місць порожній.")
            return

        for s in spots:
            allowed = sorted(ALLOWED_SPOT_TRANSITIONS.get(s.status, set()))
            print(f"  ID {s.id}: код={s.spot_code}, зона={s.zone}, поточний стан={s.status} | дозволені переходи -> {allowed}")

        spot_id = self._read_int("\nВведіть ID паркувального місця: ", min_value=1)
        if spot_id is None:
            return

        spot = self.db.get_spot_by_id(spot_id)
        if spot is None:
            print(f"Відмова: паркувальне місце з ID {spot_id} не знайдено.")
            return

        print("\nОберіть новий стан:")
        print("1. free (вільне)")
        print("2. reserved (заброньоване)")
        print("3. occupied (зайняте)")
        print("4. maintenance (на обслуговуванні)")
        status_map = {
            "1": "free",
            "2": "reserved",
            "3": "occupied",
            "4": "maintenance",
        }
        choice = input("Ваш вибір: ").strip()
        target_status = status_map.get(choice)
        if target_status is None:
            print("Помилка валідації: оберіть коректний пункт (1-4).")
            return

        updated_spot = self._execute_db_operation(
            lambda: self.db.change_spot_status_tx(spot_id, target_status),
            error_prefix="Відмова",
        )
        if updated_spot is not None:
            print(f"Стан місця {updated_spot.spot_code} успішно змінено: '{spot.status}' -> '{updated_spot.status}'.")
            print(f"  Оновлений запис у SQLite: {updated_spot}")

    def edit_or_delete_record(self) -> None:
        print("\n--- Редагування або видалення запису ---")
        print("1. Редагувати тарифне правило")
        print("2. Видалити тарифне правило")
        print("3. Редагувати паркувальне місце")
        print("4. Видалити паркувальне місце")
        print("5. Редагувати автомобіль")
        print("6. Видалити автомобіль")
        choice = input("Оберіть дію: ").strip()

        actions = {
            "1": self._edit_tariff,
            "2": self._delete_tariff,
            "3": self._edit_spot,
            "4": self._delete_spot,
            "5": self._edit_vehicle,
            "6": self._delete_vehicle,
        }
        handler = actions.get(choice)
        if handler is None:
            print("Помилка вибору: невірний пункт підменю (оберіть 1-6).")
            return
        handler()

    def _edit_tariff(self) -> None:
        tariff_id = self._read_int("Введіть ID тарифу для редагування: ", min_value=1)
        if tariff_id is None:
            return
        existing = self.db.get_tariff_by_id(tariff_id)
        if existing is None:
            print(f"Відмова: тариф з ID {tariff_id} не знайдено.")
            return

        print(f"Поточний запис: {existing}")
        name = input(f"Нова назва [{existing.name}]: ").strip() or existing.name
        hourly_rate = self._read_optional_float(
            f"Нова погодинна ставка [{existing.hourly_rate}]: ",
            default=existing.hourly_rate,
            min_value=0.01,
            max_value=10000.0,
        )
        if hourly_rate is None:
            return
        min_minutes = self._read_optional_int(
            f"Новий мінімальний час, хв [{existing.min_minutes}]: ",
            default=existing.min_minutes,
            min_value=0,
            max_value=1440,
        )
        if min_minutes is None:
            return
        description = input(f"Новий опис [{existing.description}]: ").strip() or existing.description

        updated = TariffRule(
            id=existing.id,
            name=name,
            hourly_rate=hourly_rate,
            min_minutes=min_minutes,
            description=description,
        )
        if not updated.validate():
            print("Помилка валідації: назва не може бути порожньою, ставка > 0, мінімальний час >= 0.")
            return

        ok = self._execute_db_operation(
            lambda: self.db.update_tariff(updated),
            integrity_message="тариф з такою назвою вже існує або порушено умову.",
        )
        if ok:
            print(f"Оновлено: {self.db.get_tariff_by_id(existing.id)}")

    def _delete_tariff(self) -> None:
        tariff_id = self._read_int("Введіть ID тарифу для видалення: ", min_value=1)
        if tariff_id is None:
            return
        existing = self.db.get_tariff_by_id(tariff_id)
        if existing is None:
            print(f"Відмова: тариф з ID {tariff_id} не знайдено.")
            return

        linked_spots = [s for s in self.db.get_all_spots() if s.tariff_id == tariff_id]
        if linked_spots:
            codes = ", ".join(s.spot_code for s in linked_spots)
            print(
                f"Відмова: неможливо видалити тариф '{existing.name}' (ID {tariff_id}), "
                f"бо до нього прив'язані місця: {codes}."
            )
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення тарифу?"):
            print("Видалення скасовано.")
            return

        ok = self._execute_db_operation(
            lambda: self.db.delete_tariff(tariff_id),
            error_prefix="Відмова",
            integrity_message="неможливо видалити тариф, бо до нього прив'язані місця.",
        )
        if ok:
            print(f"Тариф з ID {tariff_id} видалено.")

    def _edit_spot(self) -> None:
        spot_id = self._read_int("Введіть ID паркувального місця для редагування: ", min_value=1)
        if spot_id is None:
            return
        existing = self.db.get_spot_by_id(spot_id)
        if existing is None:
            print(f"Відмова: паркувальне місце з ID {spot_id} не знайдено.")
            return

        print(f"Поточний запис: {existing}")
        new_code = input(f"Новий код місця [{existing.spot_code}]: ").strip() or existing.spot_code
        new_zone = input(f"Нова зона [{existing.zone}]: ").strip() or existing.zone
        new_tariff_id = self._read_optional_int(
            f"Новий ID тарифу [{existing.tariff_id}]: ",
            default=existing.tariff_id,
            min_value=1,
        )
        if new_tariff_id is None:
            return

        if existing.status == "occupied" and new_tariff_id != existing.tariff_id:
            print("Відмова: не можна змінювати тариф для зайнятого місця.")
            return

        if self.db.get_tariff_by_id(new_tariff_id) is None:
            print(f"Відмова: тариф з ID {new_tariff_id} не існує.")
            return

        updated = ParkingSpot(
            id=existing.id,
            spot_code=new_code,
            zone=new_zone,
            tariff_id=new_tariff_id,
            status=existing.status,
        )
        ok = self._execute_db_operation(
            lambda: self.db.update_spot(updated),
            integrity_message="місце з таким кодом уже існує або порушено зв'язок.",
        )
        if ok:
            print(f"Оновлено: {self.db.get_spot_by_id(existing.id)}")

    def _delete_spot(self) -> None:
        spot_id = self._read_int("Введіть ID паркувального місця для видалення: ", min_value=1)
        if spot_id is None:
            return
        existing = self.db.get_spot_by_id(spot_id)
        if existing is None:
            print(f"Відмова: паркувальне місце з ID {spot_id} не знайдено.")
            return

        if existing.status != "free":
            print(f"Відмова: видалити можна лише вільне місце (поточний статус: {existing.status}).")
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення паркувального місця?"):
            print("Видалення скасовано.")
            return

        ok = self._execute_db_operation(
            lambda: self.db.delete_spot(spot_id),
            error_prefix="Відмова",
            integrity_message="неможливо видалити місце, бо з ним пов'язані сесії.",
        )
        if ok:
            print(f"Паркувальне місце з ID {spot_id} видалено.")

    def _edit_vehicle(self) -> None:
        vehicle_id = self._read_int("Введіть ID автомобіля для редагування: ", min_value=1)
        if vehicle_id is None:
            return
        existing = self.db.get_vehicle_by_id(vehicle_id)
        if existing is None:
            print(f"Відмова: автомобіль з ID {vehicle_id} не знайдено.")
            return

        print(f"Поточний запис: {existing}")
        plate = input(f"Новий номер [{existing.plate_number}]: ").strip() or existing.plate_number
        model = input(f"Нова марка/модель [{existing.model}]: ").strip() or existing.model
        contact = input(f"Новий контакт [{existing.owner_contact}]: ").strip() or existing.owner_contact

        updated = Vehicle(
            id=existing.id,
            plate_number=plate,
            model=model,
            owner_contact=contact,
        )
        if not updated.validate():
            print("Помилка валідації: усі поля автомобіля мають бути заповнені.")
            return

        ok = self._execute_db_operation(
            lambda: self.db.update_vehicle(updated),
            integrity_message="автомобіль з таким номером уже зареєстровано.",
        )
        if ok:
            print(f"Оновлено: {self.db.get_vehicle_by_id(existing.id)}")

    def _delete_vehicle(self) -> None:
        vehicle_id = self._read_int("Введіть ID автомобіля для видалення: ", min_value=1)
        if vehicle_id is None:
            return
        existing = self.db.get_vehicle_by_id(vehicle_id)
        if existing is None:
            print(f"Відмова: автомобіль з ID {vehicle_id} не знайдено.")
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення автомобіля?"):
            print("Видалення скасовано.")
            return

        ok = self._execute_db_operation(
            lambda: self.db.delete_vehicle(vehicle_id),
            error_prefix="Відмова",
            integrity_message="неможливо видалити авто, бо за ним закріплені сесії.",
        )
        if ok:
            print(f"Автомобіль з ID {vehicle_id} видалено.")