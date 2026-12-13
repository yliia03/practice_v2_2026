from datetime import datetime
import sqlite3
from database import ALLOWED_SPOT_TRANSITIONS, DatabaseManager
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

STUB_MESSAGE = "Функція буде реалізована пізніше."


class ParkingService:
    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager()

    def _read_int(self, prompt: str) -> int | None:
        raw = input(prompt).strip()
        try:
            return int(raw)
        except ValueError:
            print("Помилка: введіть коректне ціле число.")
            return None

    def _confirm_action(self, prompt: str) -> bool:
        answer = input(f"{prompt} (y/n): ").strip().lower()
        return answer in ("y", "yes", "так", "т")

    def add_tariff(self) -> None:
        print("\n--- Додавання тарифного правила ---")
        name = input("Назва тарифу: ").strip()
        try:
            hourly_rate = float(input("Погодинна ставка (грн): ").strip().replace(",", "."))
            min_minutes = int(input("Мінімальний час (хв, напр. 60): ").strip())
        except ValueError:
            print("Помилка: ставка має бути числом, а хвилини — цілим числом.")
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
            print("Помилка: перевірте назву, ставку (> 0) та мінімальний час (>= 0).")
            return

        try:
            saved = self.db.insert_tariff(tariff)
            print(f"Тариф додано: {saved}")
        except sqlite3.IntegrityError:
            print("Помилка: тариф з такою назвою вже існує.")

    def add_parking_spot(self) -> None:
        print("\n--- Додавання паркувального місця ---")
        tariffs = self.db.get_all_tariffs()
        if not tariffs:
            print("Спочатку додайте хоча б одне тарифне правило (пункт 1).")
            return

        print("Доступні тарифи:")
        for t in tariffs:
            print(f"  ID {t.id}: {t.name} ({t.hourly_rate:.2f} грн/год)")

        spot_code = input("Код місця (напр. A-01): ").strip()
        zone = input("Зона / сектор: ").strip()
        tariff_id = self._read_int("ID тарифного правила: ")
        if tariff_id is None:
            return

        if not spot_code or not zone:
            print("Помилка: код місця та зона не можуть бути порожніми.")
            return

        if self.db.get_tariff_by_id(tariff_id) is None:
            print(f"Помилка: тариф з ID {tariff_id} не знайдено.")
            return

        spot = ParkingSpot(id=0, spot_code=spot_code, zone=zone, tariff_id=tariff_id, status="free")
        try:
            saved = self.db.insert_spot(spot)
            print(f"Паркувальне місце додано: {saved}")
        except sqlite3.IntegrityError:
            print("Помилка: місце з таким кодом вже існує.")

    def register_vehicle(self) -> None:
        print("\n--- Реєстрація автомобіля ---")
        plate_number = input("Державний номер: ").strip()
        model = input("Марка та модель: ").strip()
        owner_contact = input("Контакт власника: ").strip()

        vehicle = Vehicle(
            id=0,
            plate_number=plate_number,
            model=model,
            owner_contact=owner_contact,
        )
        if not vehicle.validate():
            print("Помилка: усі поля автомобіля є обов'язковими.")
            return

        try:
            saved = self.db.insert_vehicle(vehicle)
            print(f"Автомобіль зареєстровано: {saved}")
        except sqlite3.IntegrityError:
            print("Помилка: автомобіль з таким номером вже зареєстровано.")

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

    def start_parking_session(self) -> None:
        print("\n--- Початок сесії паркування ---")
        spots = self.db.get_all_spots()
        vehicles = self.db.get_all_vehicles()

        if not spots:
            print("Немає доступних паркувальних місць. Спочатку додайте місце (пункт 2).")
            return
        if not vehicles:
            print("Немає зареєстрованих автомобілів. Спочатку зареєструйте авто (пункт 3).")
            return

        print("Паркувальні місця:")
        for s in spots:
            print(f"  ID {s.id}: код={s.spot_code}, зона={s.zone}, тариф_ID={s.tariff_id}, статус={s.status}")

        print("\nЗареєстровані автомобілі:")
        for v in vehicles:
            print(f"  ID {v.id}: номер={v.plate_number}, модель={v.model}, контакт={v.owner_contact}")

        spot_id = self._read_int("\nВведіть ID паркувального місця: ")
        if spot_id is None:
            return
        vehicle_id = self._read_int("Введіть ID автомобіля: ")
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

        start_time_dt = datetime.now()
        new_session = ParkingSession(
            id=0,
            spot_id=spot.id,
            vehicle_id=vehicle.id,
            start_time=start_time_dt,
            end_time=None,
            total_cost=0.0,
            status="active",
        )

        try:
            created = self.db.start_parking_session_tx(new_session)
            updated_spot = self.db.get_spot_by_id(spot.id)
            print("Сесію паркування успішно розпочато!")
            print(f"  Сесія: {created}")
            print(f"  Авто: {vehicle.plate_number} ({vehicle.model})")
            print(f"  Оновлене місце: {updated_spot}")
        except ValueError as err:
            print(f"Відмова: {err}")
        except sqlite3.IntegrityError as err:
            print(f"Помилка цілісності даних: {err}")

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
            print("Невірний вибір дії.")
            return

        session_id = self._read_int("Введіть ID сесії: ")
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
            try:
                completed_session, elapsed_min, cost = self.db.finish_parking_session_tx(
                    session_id,
                    end_time=datetime.now(),
                )
                freed_spot = self.db.get_spot_by_id(completed_session.spot_id)
                print("Сесію паркування успішно завершено!")
                print(f"  Тривалість: {elapsed_min} хв | Вартість до сплати: {cost:.2f} грн")
                print(f"  Оновлена сесія: {completed_session}")
                print(f"  Оновлене місце: {freed_spot}")
            except ValueError as err:
                print(f"Відмова: {err}")
        else:
            if not self._confirm_action(f"Підтвердити скасування активної сесії ID {session_id}?"):
                print("Скасування відхилено користувачем.")
                return
            try:
                cancelled_session = self.db.cancel_parking_session_tx(session_id)
                freed_spot = self.db.get_spot_by_id(cancelled_session.spot_id)
                print("Активну сесію скасовано (вартість 0.00 грн).")
                print(f"  Оновлена сесія: {cancelled_session}")
                print(f"  Оновлене місце: {freed_spot}")
            except ValueError as err:
                print(f"Відмова: {err}")

    def manage_spot_status(self) -> None:
        print("\n--- Керування станами паркувального місця ---")
        spots = self.db.get_all_spots()
        if not spots:
            print("Список паркувальних місць порожній.")
            return

        for s in spots:
            allowed = sorted(ALLOWED_SPOT_TRANSITIONS.get(s.status, set()))
            print(f"  ID {s.id}: код={s.spot_code}, зона={s.zone}, поточний стан={s.status} | дозволені переходи -> {allowed}")

        spot_id = self._read_int("\nВведіть ID паркувального місця: ")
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
            print("Помилка: оберіть коректний пункт (1-4).")
            return

        try:
            updated_spot = self.db.change_spot_status_tx(spot_id, target_status)
            print(f"Стан місця {updated_spot.spot_code} успішно змінено: '{spot.status}' -> '{updated_spot.status}'.")
            print(f"  Оновлений запис у SQLite: {updated_spot}")
        except ValueError as err:
            print(f"Відмова: {err}")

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
            print("Невірний вибір дії.")
            return
        handler()

    def _edit_tariff(self) -> None:
        tariff_id = self._read_int("Введіть ID тарифу для редагування: ")
        if tariff_id is None:
            return
        existing = self.db.get_tariff_by_id(tariff_id)
        if existing is None:
            print(f"Тариф з ID {tariff_id} не знайдено.")
            return

        print(f"Поточний запис: {existing}")
        name = input(f"Нова назва [{existing.name}]: ").strip() or existing.name
        raw_rate = input(f"Нова погодинна ставка [{existing.hourly_rate}]: ").strip().replace(",", ".")
        raw_min = input(f"Новий мінімальний час, хв [{existing.min_minutes}]: ").strip()
        description = input(f"Новий опис [{existing.description}]: ").strip()
        if not description:
            description = existing.description

        try:
            hourly_rate = float(raw_rate) if raw_rate else existing.hourly_rate
            min_minutes = int(raw_min) if raw_min else existing.min_minutes
        except ValueError:
            print("Помилка: некоректний числовий формат ставки або хвилин.")
            return

        updated = TariffRule(
            id=existing.id,
            name=name,
            hourly_rate=hourly_rate,
            min_minutes=min_minutes,
            description=description,
        )
        if not updated.validate():
            print("Помилка: назва не може бути порожньою, ставка > 0, мінімальний час >= 0.")
            return

        try:
            if self.db.update_tariff(updated):
                print(f"Оновлено: {self.db.get_tariff_by_id(existing.id)}")
        except sqlite3.IntegrityError:
            print("Помилка: тариф з такою назвою вже існує.")

    def _delete_tariff(self) -> None:
        tariff_id = self._read_int("Введіть ID тарифу для видалення: ")
        if tariff_id is None:
            return
        existing = self.db.get_tariff_by_id(tariff_id)
        if existing is None:
            print(f"Тариф з ID {tariff_id} не знайдено.")
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення тарифу?"):
            print("Видалення скасовано.")
            return

        try:
            if self.db.delete_tariff(tariff_id):
                print(f"Тариф з ID {tariff_id} видалено.")
        except sqlite3.IntegrityError:
            print("Відмова: неможливо видалити тариф, оскільки до нього прив'язані паркувальні місця.")

    def _edit_spot(self) -> None:
        spot_id = self._read_int("Введіть ID паркувального місця для редагування: ")
        if spot_id is None:
            return
        existing = self.db.get_spot_by_id(spot_id)
        if existing is None:
            print(f"Паркувальне місце з ID {spot_id} не знайдено.")
            return

        print(f"Поточний запис: {existing}")
        new_code = input(f"Новий код місця [{existing.spot_code}]: ").strip() or existing.spot_code
        new_zone = input(f"Нова зона [{existing.zone}]: ").strip() or existing.zone
        raw_tariff_id = input(f"Новий ID тарифу [{existing.tariff_id}]: ").strip()

        try:
            new_tariff_id = int(raw_tariff_id) if raw_tariff_id else existing.tariff_id
        except ValueError:
            print("Помилка: ID тарифу має бути цілим числом.")
            return

        if existing.status == "occupied" and new_tariff_id != existing.tariff_id:
            print("Помилка: не можна змінювати тариф для зайнятого місця.")
            return

        if self.db.get_tariff_by_id(new_tariff_id) is None:
            print(f"Помилка: тариф з ID {new_tariff_id} не існує.")
            return

        updated = ParkingSpot(
            id=existing.id,
            spot_code=new_code,
            zone=new_zone,
            tariff_id=new_tariff_id,
            status=existing.status,
        )
        try:
            if self.db.update_spot(updated):
                print(f"Оновлено: {self.db.get_spot_by_id(existing.id)}")
        except sqlite3.IntegrityError:
            print("Помилка: місце з таким кодом вже існує.")

    def _delete_spot(self) -> None:
        spot_id = self._read_int("Введіть ID паркувального місця для видалення: ")
        if spot_id is None:
            return
        existing = self.db.get_spot_by_id(spot_id)
        if existing is None:
            print(f"Паркувальне місце з ID {spot_id} не знайдено.")
            return

        if existing.status != "free":
            print(f"Відмова: видалити можна лише вільне місце (поточний статус: {existing.status}).")
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення паркувального місця?"):
            print("Видалення скасовано.")
            return

        try:
            if self.db.delete_spot(spot_id):
                print(f"Паркувальне місце з ID {spot_id} видалено.")
        except sqlite3.IntegrityError:
            print("Відмова: неможливо видалити місце, оскільки з ним пов'язані сесії паркування.")

    def _edit_vehicle(self) -> None:
        vehicle_id = self._read_int("Введіть ID автомобіля для редагування: ")
        if vehicle_id is None:
            return
        existing = self.db.get_vehicle_by_id(vehicle_id)
        if existing is None:
            print(f"Автомобіль з ID {vehicle_id} не знайдено.")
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
            print("Помилка: усі поля автомобіля мають бути заповнені.")
            return

        try:
            if self.db.update_vehicle(updated):
                print(f"Оновлено: {self.db.get_vehicle_by_id(existing.id)}")
        except sqlite3.IntegrityError:
            print("Помилка: автомобіль з таким номером вже зареєстровано.")

    def _delete_vehicle(self) -> None:
        vehicle_id = self._read_int("Введіть ID автомобіля для видалення: ")
        if vehicle_id is None:
            return
        existing = self.db.get_vehicle_by_id(vehicle_id)
        if existing is None:
            print(f"Автомобіль з ID {vehicle_id} не знайдено.")
            return

        print(f"Знайдено: {existing}")
        if not self._confirm_action("Підтвердити видалення автомобіля?"):
            print("Видалення скасовано.")
            return

        try:
            if self.db.delete_vehicle(vehicle_id):
                print(f"Автомобіль з ID {vehicle_id} видалено.")
        except sqlite3.IntegrityError:
            print("Відмова: неможливо видалити автомобіль, оскільки за ним закріплені сесії паркування.")