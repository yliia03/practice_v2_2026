import sqlite3
from database import DatabaseManager
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

STUB_MESSAGE = "Функція буде реалізована пізніше."


class ParkingService:

    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager()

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
        try:
            tariff_id = int(input("ID тарифного правила: ").strip())
        except ValueError:
            print("Помилка: ID тарифу має бути цілим числом.")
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

        print("\nСесії паркування:")
        if not sessions:
            print("  Список сесій паркування порожній.")
        else:
            for sess in sessions:
                print(f"  {sess}")

    def start_parking_session(self) -> None:
        print(STUB_MESSAGE)

    def finish_parking_session(self) -> None:
        print(STUB_MESSAGE)

    def manage_spot_status(self) -> None:
        print(STUB_MESSAGE)

    def edit_or_delete_record(self) -> None:
        print(STUB_MESSAGE)