from datetime import datetime
import math


class TariffRule:
    

    def __init__(
        self,
        id: int,
        name: str,
        hourly_rate: float,
        min_minutes: int = 60,
        description: str = "",
    ) -> None:
        self.id = id
        self.name = name
        self.hourly_rate = float(hourly_rate)
        self.min_minutes = int(min_minutes)
        self.description = description

    def validate(self) -> bool:
        return bool(self.name.strip()) and self.hourly_rate > 0 and self.min_minutes >= 0

    def calculate_cost(self, duration_minutes: int) -> float:
        if duration_minutes < 0:
            raise ValueError("Тривалість стоянки не може бути від'ємною.")
        effective_minutes = max(duration_minutes, self.min_minutes)
        hours = math.ceil(effective_minutes / 60) if effective_minutes > 0 else 0
        return round(hours * self.hourly_rate, 2)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "hourly_rate": self.hourly_rate,
            "min_minutes": self.min_minutes,
            "description": self.description,
        }

    def __str__(self) -> str:
        return (
            f"TariffRule(id={self.id}, name='{self.name}', "
            f"rate={self.hourly_rate:.2f} грн/год, min={self.min_minutes} хв)"
        )


class ParkingSpot:
    """Паркувальне місце та керування його станом."""

    ALLOWED_STATUSES = ("free", "occupied", "maintenance")

    def __init__(
        self,
        id: int,
        spot_code: str,
        zone: str,
        tariff_id: int,
        status: str = "free",
    ) -> None:
        if status not in self.ALLOWED_STATUSES:
            raise ValueError(f"Некоректний статус місця: {status}")
        self.id = id
        self.spot_code = spot_code.strip().upper()
        self.zone = zone.strip()
        self.tariff_id = tariff_id
        self.status = status

    def is_available(self) -> bool:
        return self.status == "free"

    def occupy(self) -> None:
        if self.status != "free":
            raise ValueError(f"Місце {self.spot_code} недоступне для зайняття (статус: {self.status}).")
        self.status = "occupied"

    def release(self) -> None:
        if self.status != "occupied":
            raise ValueError(f"Місце {self.spot_code} не зайняте (статус: {self.status}).")
        self.status = "free"

    def set_maintenance(self, enabled: bool) -> None:
        if enabled:
            if self.status == "occupied":
                raise ValueError(f"Неможливо перевести зайняте місце {self.spot_code} на обслуговування.")
            self.status = "maintenance"
        else:
            if self.status == "maintenance":
                self.status = "free"

    def __str__(self) -> str:
        return (
            f"ParkingSpot(id={self.id}, code='{self.spot_code}', "
            f"zone='{self.zone}', tariff_id={self.tariff_id}, status='{self.status}')"
        )


class Vehicle:
    """Транспортний засіб, зареєстрований у системі."""

    def __init__(
        self,
        id: int,
        plate_number: str,
        model: str,
        owner_contact: str,
    ) -> None:
        self.id = id
        self.plate_number = plate_number
        self.model = model.strip()
        self.owner_contact = owner_contact.strip()
        self.plate_number = self.normalize_plate()

    def normalize_plate(self) -> str:
        return " ".join(self.plate_number.upper().split())

    def validate(self) -> bool:
        return bool(self.plate_number) and bool(self.model) and bool(self.owner_contact)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "plate_number": self.plate_number,
            "model": self.model,
            "owner_contact": self.owner_contact,
        }

    def __str__(self) -> str:
        return (
            f"Vehicle(id={self.id}, plate='{self.plate_number}', "
            f"model='{self.model}', owner='{self.owner_contact}')"
        )


class ParkingSession:
    """Сесія паркування автомобіля на конкретному місці."""

    def __init__(
        self,
        id: int,
        spot_id: int,
        vehicle_id: int,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        total_cost: float = 0.0,
        status: str = "active",
    ) -> None:
        self.id = id
        self.spot_id = spot_id
        self.vehicle_id = vehicle_id
        self.start_time = start_time or datetime.now()
        self.end_time = end_time
        self.total_cost = float(total_cost)
        self.status = status

    def get_duration_minutes(self, current_time: datetime | None = None) -> int:
        reference_time = self.end_time if self.end_time is not None else (current_time or datetime.now())
        delta_seconds = max(0.0, (reference_time - self.start_time).total_seconds())
        return int(delta_seconds // 60)

    def complete(self, end_time: datetime, tariff: TariffRule) -> float:
        if self.status != "active":
            raise ValueError("Завершити можна лише активну сесію.")
        if end_time < self.start_time:
            raise ValueError("Час завершення не може бути раніше часу початку сесії.")
        self.end_time = end_time
        duration = self.get_duration_minutes()
        self.total_cost = tariff.calculate_cost(duration)
        self.status = "completed"
        return self.total_cost

    def cancel(self) -> None:
        if self.status != "active":
            raise ValueError("Скасувати можна лише активну сесію.")
        self.end_time = datetime.now()
        self.total_cost = 0.0
        self.status = "cancelled"

    def __str__(self) -> str:
        end_str = self.end_time.strftime("%Y-%m-%d %H:%M") if self.end_time else "active"
        return (
            f"ParkingSession(id={self.id}, spot_id={self.spot_id}, vehicle_id={self.vehicle_id}, "
            f"status='{self.status}', cost={self.total_cost:.2f}, end={end_str})"
        )