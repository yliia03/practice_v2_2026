from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class TariffRule:
    id: int
    name: str
    hourly_rate: float
    min_minutes: int = 60
    description: str = ""


@dataclass
class ParkingSpot:
    id: int
    spot_code: str
    zone: str
    tariff_id: int
    status: str = "free" 


@dataclass
class Vehicle:
    id: int
    plate_number: str
    model: str
    owner_contact: str


@dataclass
class ParkingSession:
    id: int
    spot_id: int
    vehicle_id: int
    start_time: datetime = field(default_factory=datetime.now)
    end_time: datetime | None = None
    total_cost: float = 0.0
    status: str = "active" 