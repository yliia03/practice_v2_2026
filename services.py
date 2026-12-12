from database import DatabaseManager
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

STUB_MESSAGE = "Функція буде реалізована пізніше."


class ParkingService:


    def __init__(self, db_manager: DatabaseManager | None = None) -> None:
        self.db = db_manager or DatabaseManager()

    def create_tariff_rule(
        self,
        tariff_id: int,
        name: str,
        hourly_rate: float,
        min_minutes: int = 60,
        description: str = "",
    ) -> TariffRule:
        rule = TariffRule(
            id=tariff_id,
            name=name,
            hourly_rate=hourly_rate,
            min_minutes=min_minutes,
            description=description,
        )
        if not rule.validate():
            raise ValueError("Некоректні параметри тарифного правила.")
        return rule

    def start_session(self, session_id: int, spot: ParkingSpot, vehicle: Vehicle) -> ParkingSession:
        spot.occupy()
        return ParkingSession(id=session_id, spot_id=spot.id, vehicle_id=vehicle.id)

    def complete_session(self, session: ParkingSession, spot: ParkingSpot, tariff: TariffRule, end_time) -> float:
        cost = session.complete(end_time=end_time, tariff=tariff)
        spot.release()
        return cost

    def add_tariff(self) -> None:
        print(STUB_MESSAGE)

    def add_parking_spot(self) -> None:
        print(STUB_MESSAGE)

    def register_vehicle(self) -> None:
        print(STUB_MESSAGE)

    def start_parking_session(self) -> None:
        print(STUB_MESSAGE)

    def finish_parking_session(self) -> None:
        print(STUB_MESSAGE)

    def list_spots_and_sessions(self) -> None:
        print(STUB_MESSAGE)

    def manage_spot_status(self) -> None:
        print(STUB_MESSAGE)

    def edit_or_delete_record(self) -> None:
        print(STUB_MESSAGE)