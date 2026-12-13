from datetime import datetime
import math
import sqlite3
from pathlib import Path
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

DB_PATH = Path("parking.db")

ALLOWED_SPOT_TRANSITIONS: dict[str, set[str]] = {
    "free": {"reserved", "occupied", "maintenance"},
    "reserved": {"free", "occupied", "maintenance"},
    "occupied": {"free"},
    "maintenance": {"free"},
}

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
    status TEXT NOT NULL DEFAULT 'free' CHECK (status IN ('free', 'reserved', 'occupied', 'maintenance')),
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


def _parse_dt(value: str | datetime | None) -> datetime | None:
    if value is None or isinstance(value, datetime):
        return value
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return datetime.fromisoformat(value)


def _format_dt(value: str | datetime | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M")
    return value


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
            # Якщо таблиця parking_spots уже існувала зі старим CHECK, м'яко оновлюємо обмеження
            cols = conn.execute("PRAGMA table_info(parking_spots)").fetchall()
            if cols:
                sql_row = conn.execute(
                    "SELECT sql FROM sqlite_master WHERE type='table' AND name='parking_spots'"
                ).fetchone()
                if sql_row and "'reserved'" not in (sql_row["sql"] or ""):
                    conn.executescript(
                        """
                        PRAGMA foreign_keys = OFF;
                        CREATE TABLE parking_spots_new (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            spot_code TEXT NOT NULL UNIQUE,
                            zone TEXT NOT NULL,
                            tariff_id INTEGER NOT NULL,
                            status TEXT NOT NULL DEFAULT 'free' CHECK (status IN ('free', 'reserved', 'occupied', 'maintenance')),
                            FOREIGN KEY (tariff_id) REFERENCES tariffs(id) ON DELETE RESTRICT
                        );
                        INSERT INTO parking_spots_new (id, spot_code, zone, tariff_id, status)
                        SELECT id, spot_code, zone, tariff_id, status FROM parking_spots;
                        DROP TABLE parking_spots;
                        ALTER TABLE parking_spots_new RENAME TO parking_spots;
                        PRAGMA foreign_keys = ON;
                        """
                    )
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

    def change_spot_status_tx(self, spot_id: int, new_status: str) -> ParkingSpot:
        """Перевіряє дозволеність переходу стану та зберігає новий статус у SQLite."""
        valid_statuses = set(ALLOWED_SPOT_TRANSITIONS.keys())
        if new_status not in valid_statuses:
            raise ValueError(f"Невідомий стан '{new_status}'. Доступні: {sorted(valid_statuses)}.")

        conn = self.get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            row = conn.execute(
                "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots WHERE id = ?",
                (spot_id,),
            ).fetchone()
            if row is None:
                raise ValueError(f"Паркувальне місце з ID {spot_id} не знайдено.")

            current_status = str(row["status"])
            if current_status == new_status:
                raise ValueError(f"Місце {row['spot_code']} уже перебуває у стані '{current_status}'.")

            allowed_targets = ALLOWED_SPOT_TRANSITIONS.get(current_status, set())
            if new_status not in allowed_targets:
                raise ValueError(
                    f"Заборонений перехід стану для місця {row['spot_code']}: "
                    f"'{current_status}' -> '{new_status}'."
                )

            if current_status == "occupied" and new_status == "free":
                active_sess = conn.execute(
                    "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1",
                    (spot_id,),
                ).fetchone()
                if active_sess is not None:
                    raise ValueError(
                        f"Неможливо вручну перевести місце {row['spot_code']} у 'free', "
                        "поки є активна сесія. Спочатку завершіть або скасуйте сесію (пункт 5)."
                    )

            conn.execute(
                "UPDATE parking_spots SET status = ? WHERE id = ?",
                (new_status, spot_id),
            )
            conn.commit()

            return ParkingSpot(
                id=int(row["id"]),
                spot_code=str(row["spot_code"]),
                zone=str(row["zone"]),
                tariff_id=int(row["tariff_id"]),
                status=new_status,
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()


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
                start_time=_parse_dt(row["start_time"]),
                end_time=_parse_dt(row["end_time"]),
                total_cost=row["total_cost"],
                status=row["status"],
            )
            for row in rows
        ]

    def get_session_by_id(self, session_id: int) -> ParkingSession | None:
        sql = """
        SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
        FROM parking_sessions
        WHERE id = ?
        """
        with self.get_connection() as conn:
            row = conn.execute(sql, (session_id,)).fetchone()
        if row is None:
            return None
        return ParkingSession(
            id=row["id"],
            spot_id=row["spot_id"],
            vehicle_id=row["vehicle_id"],
            start_time=_parse_dt(row["start_time"]),
            end_time=_parse_dt(row["end_time"]),
            total_cost=row["total_cost"],
            status=row["status"],
        )

    def has_active_session_for_spot(self, spot_id: int) -> bool:
        sql = "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1"
        with self.get_connection() as conn:
            return conn.execute(sql, (spot_id,)).fetchone() is not None

    def has_active_session_for_vehicle(self, vehicle_id: int) -> bool:
        sql = "SELECT 1 FROM parking_sessions WHERE vehicle_id = ? AND status = 'active' LIMIT 1"
        with self.get_connection() as conn:
            return conn.execute(sql, (vehicle_id,)).fetchone() is not None

    def start_parking_session_tx(self, session: ParkingSession) -> ParkingSession:
        """Створює активну сесію та переводить місце у статус 'occupied' в одній транзакції."""
        insert_sql = """
        INSERT INTO parking_sessions (spot_id, vehicle_id, start_time, end_time, total_cost, status)
        VALUES (?, ?, ?, ?, ?, ?)
        """
        update_spot_sql = """
        UPDATE parking_spots
        SET status = 'occupied'
        WHERE id = ? AND status IN ('free', 'reserved')
        """
        conn = self.get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            spot_row = conn.execute(
                "SELECT status FROM parking_spots WHERE id = ?",
                (session.spot_id,),
            ).fetchone()
            if spot_row is None:
                raise ValueError(f"Паркувальне місце з ID {session.spot_id} не знайдено.")
            if spot_row["status"] not in ("free", "reserved"):
                raise ValueError(
                    f"Місце з ID {session.spot_id} недоступне для початку сесії (поточний стан: {spot_row['status']})."
                )

            active_spot = conn.execute(
                "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1",
                (session.spot_id,),
            ).fetchone()
            if active_spot is not None:
                raise ValueError(f"На місці з ID {session.spot_id} уже є активна сесія.")

            active_vehicle = conn.execute(
                "SELECT 1 FROM parking_sessions WHERE vehicle_id = ? AND status = 'active' LIMIT 1",
                (session.vehicle_id,),
            ).fetchone()
            if active_vehicle is not None:
                raise ValueError(f"Автомобіль з ID {session.vehicle_id} уже має активну сесію паркування.")

            start_time_str = _format_dt(session.start_time) or datetime.now().strftime("%Y-%m-%d %H:%M")
            end_time_str = _format_dt(session.end_time)

            cursor = conn.execute(
                insert_sql,
                (
                    session.spot_id,
                    session.vehicle_id,
                    start_time_str,
                    end_time_str,
                    session.total_cost,
                    "active",
                ),
            )
            spot_updated = conn.execute(update_spot_sql, (session.spot_id,))
            if spot_updated.rowcount != 1:
                raise RuntimeError("Не вдалося оновити стан паркувального місця на 'occupied'.")

            conn.commit()
            if cursor.lastrowid is None:
                raise RuntimeError("Не вдалося отримати ID нової сесії паркування.")
            session.id = int(cursor.lastrowid)
            session.status = "active"
            return session
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def finish_parking_session_tx(
        self,
        session_id: int,
        end_time: datetime | None = None,
    ) -> tuple[ParkingSession, int, float]:
        """Завершує активну сесію, розраховує вартість та звільняє місце ('free') в одній транзакції."""
        conn = self.get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            row = conn.execute(
                """
                SELECT s.id, s.spot_id, s.vehicle_id, s.start_time, s.end_time, s.total_cost, s.status,
                       t.hourly_rate, t.min_minutes
                FROM parking_sessions s
                JOIN parking_spots p ON p.id = s.spot_id
                JOIN tariffs t ON t.id = p.tariff_id
                WHERE s.id = ?
                """,
                (session_id,),
            ).fetchone()

            if row is None:
                raise ValueError(f"Сесію з ID {session_id} не знайдено.")
            if row["status"] == "completed":
                raise ValueError(f"Сесію з ID {session_id} уже завершено (повторне завершення заборонено).")
            if row["status"] != "active":
                raise ValueError(
                    f"Сесію з ID {session_id} неможливо завершити (поточний статус: {row['status']})."
                )

            start_dt = _parse_dt(row["start_time"]) or datetime.now()
            end_dt = end_time or datetime.now()
            if end_dt < start_dt:
                raise ValueError("Час завершення сесії не може бути меншим за час початку.")

            elapsed_minutes = max(1, math.ceil((end_dt - start_dt).total_seconds() / 60))
            billable_minutes = max(elapsed_minutes, int(row["min_minutes"]))
            billable_hours = math.ceil(billable_minutes / 60)
            total_cost = round(billable_hours * float(row["hourly_rate"]), 2)

            end_time_str = _format_dt(end_dt)
            conn.execute(
                """
                UPDATE parking_sessions
                SET end_time = ?, total_cost = ?, status = 'completed'
                WHERE id = ? AND status = 'active'
                """,
                (end_time_str, total_cost, session_id),
            )
            conn.execute(
                """
                UPDATE parking_spots
                SET status = 'free'
                WHERE id = ?
                """,
                (row["spot_id"],),
            )
            conn.commit()

            updated_session = ParkingSession(
                id=int(row["id"]),
                spot_id=int(row["spot_id"]),
                vehicle_id=int(row["vehicle_id"]),
                start_time=start_dt,
                end_time=end_dt,
                total_cost=total_cost,
                status="completed",
            )
            return updated_session, elapsed_minutes, total_cost
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def cancel_parking_session_tx(self, session_id: int) -> ParkingSession:
        """Скасовує активну сесію за бізнес-правилами та повертає місце у статус 'free' в одній транзакції."""
        conn = self.get_connection()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            row = conn.execute(
                """
                SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
                FROM parking_sessions
                WHERE id = ?
                """,
                (session_id,),
            ).fetchone()

            if row is None:
                raise ValueError(f"Сесію з ID {session_id} не знайдено.")
            if row["status"] == "completed":
                raise ValueError(f"Сесію з ID {session_id} уже завершено — скасування неможливе.")
            if row["status"] == "cancelled":
                raise ValueError(f"Сесію з ID {session_id} уже скасовано (повторна дія заборонена).")

            end_dt = datetime.now()
            end_time_str = _format_dt(end_dt)

            conn.execute(
                """
                UPDATE parking_sessions
                SET end_time = ?, total_cost = 0.0, status = 'cancelled'
                WHERE id = ? AND status = 'active'
                """,
                (end_time_str, session_id),
            )
            conn.execute(
                """
                UPDATE parking_spots
                SET status = 'free'
                WHERE id = ?
                """,
                (row["spot_id"],),
            )
            conn.commit()

            return ParkingSession(
                id=int(row["id"]),
                spot_id=int(row["spot_id"]),
                vehicle_id=int(row["vehicle_id"]),
                start_time=_parse_dt(row["start_time"]),
                end_time=end_dt,
                total_cost=0.0,
                status="cancelled",
            )
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()