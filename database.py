import sqlite3
from pathlib import Path
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

DB_PATH = Path("parking.db")

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS tariffs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    hourly_rate REAL NOT NULL CHECK (hourly_rate > 0),
    min_minutes INTEGER NOT NULL DEFAULT 60 CHECK (min_minutes >= 0),
    description TEXT
);

CREATE TABLE IF NOT EXISTS parking_spots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spot_code TEXT NOT NULL UNIQUE,
    zone TEXT NOT NULL,
    tariff_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'free' CHECK (status IN ('free', 'occupied', 'maintenance')),
    FOREIGN KEY (tariff_id) REFERENCES tariffs(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS vehicles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plate_number TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL,
    owner_contact TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parking_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    spot_id INTEGER NOT NULL,
    vehicle_id INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT,
    total_cost REAL NOT NULL DEFAULT 0.0 CHECK (total_cost >= 0),
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'completed', 'cancelled')),
    FOREIGN KEY (spot_id) REFERENCES parking_spots(id) ON DELETE RESTRICT,
    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE RESTRICT
);
"""


class DatabaseManager:

    def __init__(self, db_path: Path = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.init_schema()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_schema(self) -> None:
        with self.get_connection() as conn:
            conn.executescript(SCHEMA_SQL)
            conn.commit()


    def insert_tariff(self, tariff: TariffRule) -> TariffRule:
        sql = """
        INSERT INTO tariffs (name, hourly_rate, min_minutes, description)
        VALUES (?, ?, ?, ?)
        """
        with self.get_connection() as conn:
            cursor = conn.execute(
                sql,
                (tariff.name, tariff.hourly_rate, tariff.min_minutes, tariff.description),
            )
            conn.commit()
            if cursor.lastrowid is None:
                raise RuntimeError("Не вдалося отримати ID нового тарифу після вставки.")
            tariff.id = int(cursor.lastrowid)
        return tariff

    def get_all_tariffs(self) -> list[TariffRule]:
        sql = "SELECT id, name, hourly_rate, min_minutes, description FROM tariffs ORDER BY id"
        with self.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            TariffRule(
                id=row["id"],
                name=row["name"],
                hourly_rate=row["hourly_rate"],
                min_minutes=row["min_minutes"],
                description=row["description"] or "",
            )
            for row in rows
        ]

    def get_tariff_by_id(self, tariff_id: int) -> TariffRule | None:
        sql = "SELECT id, name, hourly_rate, min_minutes, description FROM tariffs WHERE id = ?"
        with self.get_connection() as conn:
            row = conn.execute(sql, (tariff_id,)).fetchone()
        if row is None:
            return None
        return TariffRule(
            id=row["id"],
            name=row["name"],
            hourly_rate=row["hourly_rate"],
            min_minutes=row["min_minutes"],
            description=row["description"] or "",
        )

    def update_tariff(self, tariff: TariffRule) -> bool:
        sql = """
        UPDATE tariffs
        SET name = ?, hourly_rate = ?, min_minutes = ?, description = ?
        WHERE id = ?
        """
        with self.get_connection() as conn:
            cursor = conn.execute(
                sql,
                (tariff.name, tariff.hourly_rate, tariff.min_minutes, tariff.description, tariff.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_tariff(self, tariff_id: int) -> bool:
        sql = "DELETE FROM tariffs WHERE id = ?"
        with self.get_connection() as conn:
            cursor = conn.execute(sql, (tariff_id,))
            conn.commit()
            return cursor.rowcount > 0


    def insert_spot(self, spot: ParkingSpot) -> ParkingSpot:
        sql = """
        INSERT INTO parking_spots (spot_code, zone, tariff_id, status)
        VALUES (?, ?, ?, ?)
        """
        with self.get_connection() as conn:
            cursor = conn.execute(sql, (spot.spot_code, spot.zone, spot.tariff_id, spot.status))
            conn.commit()
            if cursor.lastrowid is None:
                raise RuntimeError("Не вдалося отримати ID нового паркувального місця після вставки.")
            spot.id = int(cursor.lastrowid)
        return spot

    def get_all_spots(self) -> list[ParkingSpot]:
        sql = "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots ORDER BY id"
        with self.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            ParkingSpot(
                id=row["id"],
                spot_code=row["spot_code"],
                zone=row["zone"],
                tariff_id=row["tariff_id"],
                status=row["status"],
            )
            for row in rows
        ]

    def get_spot_by_id(self, spot_id: int) -> ParkingSpot | None:
        sql = "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots WHERE id = ?"
        with self.get_connection() as conn:
            row = conn.execute(sql, (spot_id,)).fetchone()
        if row is None:
            return None
        return ParkingSpot(
            id=row["id"],
            spot_code=row["spot_code"],
            zone=row["zone"],
            tariff_id=row["tariff_id"],
            status=row["status"],
        )

    def update_spot(self, spot: ParkingSpot) -> bool:
        sql = """
        UPDATE parking_spots
        SET spot_code = ?, zone = ?, tariff_id = ?, status = ?
        WHERE id = ?
        """
        with self.get_connection() as conn:
            cursor = conn.execute(
                sql,
                (spot.spot_code, spot.zone, spot.tariff_id, spot.status, spot.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_spot(self, spot_id: int) -> bool:
        sql = "DELETE FROM parking_spots WHERE id = ?"
        with self.get_connection() as conn:
            cursor = conn.execute(sql, (spot_id,))
            conn.commit()
            return cursor.rowcount > 0


    def insert_vehicle(self, vehicle: Vehicle) -> Vehicle:
        sql = """
        INSERT INTO vehicles (plate_number, model, owner_contact)
        VALUES (?, ?, ?)
        """
        with self.get_connection() as conn:
            cursor = conn.execute(sql, (vehicle.plate_number, vehicle.model, vehicle.owner_contact))
            conn.commit()
            if cursor.lastrowid is None:
                raise RuntimeError("Не вдалося отримати ID нового автомобіля після вставки.")
            vehicle.id = int(cursor.lastrowid)
        return vehicle

    def get_all_vehicles(self) -> list[Vehicle]:
        sql = "SELECT id, plate_number, model, owner_contact FROM vehicles ORDER BY id"
        with self.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            Vehicle(
                id=row["id"],
                plate_number=row["plate_number"],
                model=row["model"],
                owner_contact=row["owner_contact"],
            )
            for row in rows
        ]

    def get_vehicle_by_id(self, vehicle_id: int) -> Vehicle | None:
        sql = "SELECT id, plate_number, model, owner_contact FROM vehicles WHERE id = ?"
        with self.get_connection() as conn:
            row = conn.execute(sql, (vehicle_id,)).fetchone()
        if row is None:
            return None
        return Vehicle(
            id=row["id"],
            plate_number=row["plate_number"],
            model=row["model"],
            owner_contact=row["owner_contact"],
        )

    def update_vehicle(self, vehicle: Vehicle) -> bool:
        sql = """
        UPDATE vehicles
        SET plate_number = ?, model = ?, owner_contact = ?
        WHERE id = ?
        """
        with self.get_connection() as conn:
            cursor = conn.execute(
                sql,
                (vehicle.plate_number, vehicle.model, vehicle.owner_contact, vehicle.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_vehicle(self, vehicle_id: int) -> bool:
        sql = "DELETE FROM vehicles WHERE id = ?"
        with self.get_connection() as conn:
            cursor = conn.execute(sql, (vehicle_id,))
            conn.commit()
            return cursor.rowcount > 0


    def get_all_sessions(self) -> list[ParkingSession]:
        sql = """
        SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
        FROM parking_sessions
        ORDER BY id
        """
        with self.get_connection() as conn:
            rows = conn.execute(sql).fetchall()
        return [
            ParkingSession(
                id=row["id"],
                spot_id=row["spot_id"],
                vehicle_id=row["vehicle_id"],
                start_time=row["start_time"],
                end_time=row["end_time"],
                total_cost=row["total_cost"],
                status=row["status"],
            )
            for row in rows
        ]