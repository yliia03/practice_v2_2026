from datetime import datetime
from pathlib import Path
import sqlite3

from models import ParkingSession, ParkingSpot, TariffRule, Vehicle

ALLOWED_SPOT_TRANSITIONS: dict[str, set[str]] = {
    "free": {"reserved", "occupied", "maintenance"},
    "reserved": {"free", "occupied", "maintenance"},
    "occupied": {"free"},
    "maintenance": {"free"},
}


class DatabaseManager:

    def __init__(self, db_path: str | Path = "parking.db") -> None:
        self.db_path = Path(db_path)
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def init_db(self) -> None:
        schema_path = Path(__file__).with_name("schema.sql")
        if schema_path.exists():
            sql_script = schema_path.read_text(encoding="utf-8")
            with self.get_connection() as conn:
                conn.executescript(sql_script)
                conn.commit()
            return

        with self.get_connection() as conn:
            conn.executescript(
                """
                PRAGMA foreign_keys = ON;

                CREATE TABLE IF NOT EXISTS tariff_rules (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
                    hourly_rate REAL NOT NULL CHECK (hourly_rate > 0),
                    min_minutes INTEGER NOT NULL DEFAULT 60 CHECK (min_minutes >= 0),
                    description TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS parking_spots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    spot_code TEXT NOT NULL UNIQUE CHECK (length(trim(spot_code)) > 0),
                    zone TEXT NOT NULL CHECK (length(trim(zone)) > 0),
                    tariff_id INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'free'
                        CHECK (status IN ('free', 'reserved', 'occupied', 'maintenance')),
                    FOREIGN KEY (tariff_id) REFERENCES tariff_rules(id) ON DELETE RESTRICT
                );

                CREATE TABLE IF NOT EXISTS vehicles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    plate_number TEXT NOT NULL UNIQUE CHECK (length(trim(plate_number)) > 0),
                    model TEXT NOT NULL CHECK (length(trim(model)) > 0),
                    owner_contact TEXT NOT NULL CHECK (length(trim(owner_contact)) > 0)
                );

                CREATE TABLE IF NOT EXISTS parking_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    spot_id INTEGER NOT NULL,
                    vehicle_id INTEGER NOT NULL,
                    start_time TEXT NOT NULL,
                    end_time TEXT,
                    total_cost REAL NOT NULL DEFAULT 0.0 CHECK (total_cost >= 0),
                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK (status IN ('active', 'completed', 'cancelled')),
                    FOREIGN KEY (spot_id) REFERENCES parking_spots(id) ON DELETE RESTRICT,
                    FOREIGN KEY (vehicle_id) REFERENCES vehicles(id) ON DELETE RESTRICT
                );
                """
            )
            conn.commit()

    @staticmethod
    def _parse_dt(value: str | None) -> datetime | None:
        if not value:
            return None
        return datetime.fromisoformat(value)

    @staticmethod
    def _format_dt(value: datetime | None) -> str | None:
        if value is None:
            return None
        return value.isoformat(sep=" ", timespec="seconds")



    def insert_tariff(self, tariff: TariffRule) -> TariffRule:
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO tariff_rules (name, hourly_rate, min_minutes, description)
                VALUES (?, ?, ?, ?)
                """,
                (tariff.name.strip(), tariff.hourly_rate, tariff.min_minutes, tariff.description.strip()),
            )
            conn.commit()
            return TariffRule(
                id=int(cursor.lastrowid or 0),
                name=tariff.name.strip(),
                hourly_rate=tariff.hourly_rate,
                min_minutes=tariff.min_minutes,
                description=tariff.description.strip(),
            )

    def get_all_tariffs(self) -> list[TariffRule]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT id, name, hourly_rate, min_minutes, description FROM tariff_rules ORDER BY id ASC"
            ).fetchall()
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
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT id, name, hourly_rate, min_minutes, description FROM tariff_rules WHERE id = ?",
                (tariff_id,),
            ).fetchone()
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
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE tariff_rules
                SET name = ?, hourly_rate = ?, min_minutes = ?, description = ?
                WHERE id = ?
                """,
                (
                    tariff.name.strip(),
                    tariff.hourly_rate,
                    tariff.min_minutes,
                    tariff.description.strip(),
                    tariff.id,
                ),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_tariff(self, tariff_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.execute("DELETE FROM tariff_rules WHERE id = ?", (tariff_id,))
            conn.commit()
            return cursor.rowcount > 0



    def insert_spot(self, spot: ParkingSpot) -> ParkingSpot:
        code = spot.spot_code.strip().upper()
        zone = spot.zone.strip()
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO parking_spots (spot_code, zone, tariff_id, status)
                VALUES (?, ?, ?, ?)
                """,
                (code, zone, spot.tariff_id, spot.status),
            )
            conn.commit()
            return ParkingSpot(
                id=int(cursor.lastrowid or 0),
                spot_code=code,
                zone=zone,
                tariff_id=spot.tariff_id,
                status=spot.status,
            )

    def get_all_spots(self) -> list[ParkingSpot]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots ORDER BY id ASC"
            ).fetchall()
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
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots WHERE id = ?",
                (spot_id,),
            ).fetchone()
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
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE parking_spots
                SET spot_code = ?, zone = ?, tariff_id = ?, status = ?
                WHERE id = ?
                """,
                (spot.spot_code.strip().upper(), spot.zone.strip(), spot.tariff_id, spot.status, spot.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_spot(self, spot_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.execute("DELETE FROM parking_spots WHERE id = ?", (spot_id,))
            conn.commit()
            return cursor.rowcount > 0

    def search_and_filter_spots(
        self,
        search_text: str | None = None,
        zone: str | None = None,
        status: str | None = None,
        sort_by: str = "id",
        descending: bool = False,
    ) -> list[ParkingSpot]:
        sort_columns = {
            "id": "s.id",
            "spot_code": "s.spot_code",
            "zone": "s.zone",
            "status": "s.status",
            "tariff_id": "s.tariff_id",
        }
        order_col = sort_columns.get(sort_by, "s.id")
        direction = "DESC" if descending else "ASC"

        query = """
            SELECT s.id, s.spot_code, s.zone, s.tariff_id, s.status
            FROM parking_spots s
            WHERE 1=1
        """
        params: list[object] = []

        if search_text and search_text.strip():
            pattern = f"%{search_text.strip().lower()}%"
            query += " AND (LOWER(s.spot_code) LIKE ? OR LOWER(s.zone) LIKE ?)"
            params.extend([pattern, pattern])

        if zone and zone.strip():
            query += " AND LOWER(s.zone) LIKE ?"
            params.append(f"%{zone.strip().lower()}%")

        if status and status.strip():
            query += " AND s.status = ?"
            params.append(status.strip())

        query += f" ORDER BY {order_col} {direction}, s.id ASC"

        with self.get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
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



    def insert_vehicle(self, vehicle: Vehicle) -> Vehicle:
        plate = vehicle.normalize_plate()
        model = vehicle.model.strip()
        contact = vehicle.owner_contact.strip()
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO vehicles (plate_number, model, owner_contact)
                VALUES (?, ?, ?)
                """,
                (plate, model, contact),
            )
            conn.commit()
            return Vehicle(
                id=int(cursor.lastrowid or 0),
                plate_number=plate,
                model=model,
                owner_contact=contact,
            )

    def get_all_vehicles(self) -> list[Vehicle]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT id, plate_number, model, owner_contact FROM vehicles ORDER BY id ASC"
            ).fetchall()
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
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT id, plate_number, model, owner_contact FROM vehicles WHERE id = ?",
                (vehicle_id,),
            ).fetchone()
            if row is None:
                return None
            return Vehicle(
                id=row["id"],
                plate_number=row["plate_number"],
                model=row["model"],
                owner_contact=row["owner_contact"],
            )

    def update_vehicle(self, vehicle: Vehicle) -> bool:
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE vehicles
                SET plate_number = ?, model = ?, owner_contact = ?
                WHERE id = ?
                """,
                (vehicle.normalize_plate(), vehicle.model.strip(), vehicle.owner_contact.strip(), vehicle.id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def delete_vehicle(self, vehicle_id: int) -> bool:
        with self.get_connection() as conn:
            cursor = conn.execute("DELETE FROM vehicles WHERE id = ?", (vehicle_id,))
            conn.commit()
            return cursor.rowcount > 0


    def get_all_sessions(self) -> list[ParkingSession]:
        with self.get_connection() as conn:
            rows = conn.execute(
                """
                SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
                FROM parking_sessions
                ORDER BY id ASC
                """
            ).fetchall()
            return [
                ParkingSession(
                    id=row["id"],
                    spot_id=row["spot_id"],
                    vehicle_id=row["vehicle_id"],
                    start_time=self._parse_dt(row["start_time"]),
                    end_time=self._parse_dt(row["end_time"]),
                    total_cost=row["total_cost"],
                    status=row["status"],
                )
                for row in rows
            ]

    def get_session_by_id(self, session_id: int) -> ParkingSession | None:
        with self.get_connection() as conn:
            row = conn.execute(
                """
                SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
                FROM parking_sessions
                WHERE id = ?
                """,
                (session_id,),
            ).fetchone()
            if row is None:
                return None
            return ParkingSession(
                id=row["id"],
                spot_id=row["spot_id"],
                vehicle_id=row["vehicle_id"],
                start_time=self._parse_dt(row["start_time"]),
                end_time=self._parse_dt(row["end_time"]),
                total_cost=row["total_cost"],
                status=row["status"],
            )

    def has_active_session_for_spot(self, spot_id: int) -> bool:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1",
                (spot_id,),
            ).fetchone()
            return row is not None

    def has_active_session_for_vehicle(self, vehicle_id: int) -> bool:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT 1 FROM parking_sessions WHERE vehicle_id = ? AND status = 'active' LIMIT 1",
                (vehicle_id,),
            ).fetchone()
            return row is not None

    def start_parking_session_tx(self, session: ParkingSession) -> ParkingSession:
        with self.get_connection() as conn:
            try:
                conn.execute("BEGIN")
                spot_row = conn.execute(
                    "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots WHERE id = ?",
                    (session.spot_id,),
                ).fetchone()
                if spot_row is None:
                    raise ValueError(f"Паркувальне місце з ID {session.spot_id} не знайдено.")
                if spot_row["status"] not in ("free", "reserved"):
                    raise ValueError(
                        f"Місце {spot_row['spot_code']} недоступне для початку сесії (статус: {spot_row['status']})."
                    )

                active_spot = conn.execute(
                    "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1",
                    (session.spot_id,),
                ).fetchone()
                if active_spot is not None:
                    raise ValueError(f"Для місця {spot_row['spot_code']} уже існує активна сесія.")

                active_veh = conn.execute(
                    "SELECT 1 FROM parking_sessions WHERE vehicle_id = ? AND status = 'active' LIMIT 1",
                    (session.vehicle_id,),
                ).fetchone()
                if active_veh is not None:
                    raise ValueError(f"Автомобіль з ID {session.vehicle_id} уже має активну сесію.")

                start_dt = session.start_time or datetime.now()
                cursor = conn.execute(
                    """
                    INSERT INTO parking_sessions (spot_id, vehicle_id, start_time, end_time, total_cost, status)
                    VALUES (?, ?, ?, NULL, 0.0, 'active')
                    """,
                    (session.spot_id, session.vehicle_id, self._format_dt(start_dt)),
                )
                conn.execute(
                    "UPDATE parking_spots SET status = 'occupied' WHERE id = ?",
                    (session.spot_id,),
                )
                conn.commit()
                return ParkingSession(
                    id=int(cursor.lastrowid or 0),
                    spot_id=session.spot_id,
                    vehicle_id=session.vehicle_id,
                    start_time=start_dt,
                    end_time=None,
                    total_cost=0.0,
                    status="active",
                )
            except Exception:
                conn.rollback()
                raise

    def finish_parking_session_tx(
        self,
        session_id: int,
        end_time: datetime | None = None,
    ) -> tuple[ParkingSession, int, float]:
        with self.get_connection() as conn:
            try:
                conn.execute("BEGIN")
                sess_row = conn.execute(
                    """
                    SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
                    FROM parking_sessions WHERE id = ?
                    """,
                    (session_id,),
                ).fetchone()
                if sess_row is None:
                    raise ValueError(f"Сесію з ID {session_id} не знайдено.")
                if sess_row["status"] != "active":
                    raise ValueError(f"Завершити можна лише активну сесію (поточний статус: {sess_row['status']}).")

                spot_row = conn.execute(
                    "SELECT id, tariff_id FROM parking_spots WHERE id = ?",
                    (sess_row["spot_id"],),
                ).fetchone()
                if spot_row is None:
                    raise ValueError(f"Паркувальне місце з ID {sess_row['spot_id']} не знайдено.")

                tariff_row = conn.execute(
                    "SELECT id, name, hourly_rate, min_minutes, description FROM tariff_rules WHERE id = ?",
                    (spot_row["tariff_id"],),
                ).fetchone()
                if tariff_row is None:
                    raise ValueError(f"Тариф з ID {spot_row['tariff_id']} не знайдено.")

                tariff = TariffRule(
                    id=tariff_row["id"],
                    name=tariff_row["name"],
                    hourly_rate=tariff_row["hourly_rate"],
                    min_minutes=tariff_row["min_minutes"],
                    description=tariff_row["description"] or "",
                )
                start_dt = self._parse_dt(sess_row["start_time"]) or datetime.now()
                end_dt = end_time or datetime.now()
                if end_dt < start_dt:
                    raise ValueError("Час завершення не може бути раніше часу початку сесії.")

                elapsed_minutes = int(max(0.0, (end_dt - start_dt).total_seconds()) // 60)
                cost = tariff.calculate_cost(elapsed_minutes)

                conn.execute(
                    """
                    UPDATE parking_sessions
                    SET end_time = ?, total_cost = ?, status = 'completed'
                    WHERE id = ?
                    """,
                    (self._format_dt(end_dt), cost, session_id),
                )
                conn.execute(
                    "UPDATE parking_spots SET status = 'free' WHERE id = ?",
                    (sess_row["spot_id"],),
                )
                conn.commit()
                completed = ParkingSession(
                    id=sess_row["id"],
                    spot_id=sess_row["spot_id"],
                    vehicle_id=sess_row["vehicle_id"],
                    start_time=start_dt,
                    end_time=end_dt,
                    total_cost=cost,
                    status="completed",
                )
                return completed, elapsed_minutes, cost
            except Exception:
                conn.rollback()
                raise

    def cancel_parking_session_tx(self, session_id: int) -> ParkingSession:
        with self.get_connection() as conn:
            try:
                conn.execute("BEGIN")
                sess_row = conn.execute(
                    """
                    SELECT id, spot_id, vehicle_id, start_time, end_time, total_cost, status
                    FROM parking_sessions WHERE id = ?
                    """,
                    (session_id,),
                ).fetchone()
                if sess_row is None:
                    raise ValueError(f"Сесію з ID {session_id} не знайдено.")
                if sess_row["status"] != "active":
                    raise ValueError(f"Скасувати можна лише активну сесію (поточний статус: {sess_row['status']}).")

                end_dt = datetime.now()
                conn.execute(
                    """
                    UPDATE parking_sessions
                    SET end_time = ?, total_cost = 0.0, status = 'cancelled'
                    WHERE id = ?
                    """,
                    (self._format_dt(end_dt), session_id),
                )
                conn.execute(
                    "UPDATE parking_spots SET status = 'free' WHERE id = ?",
                    (sess_row["spot_id"],),
                )
                conn.commit()
                return ParkingSession(
                    id=sess_row["id"],
                    spot_id=sess_row["spot_id"],
                    vehicle_id=sess_row["vehicle_id"],
                    start_time=self._parse_dt(sess_row["start_time"]),
                    end_time=end_dt,
                    total_cost=0.0,
                    status="cancelled",
                )
            except Exception:
                conn.rollback()
                raise

    def change_spot_status_tx(self, spot_id: int, target_status: str) -> ParkingSpot:
        if target_status not in ParkingSpot.ALLOWED_STATUSES:
            raise ValueError(f"Некоректний цільовий статус: {target_status}")

        with self.get_connection() as conn:
            try:
                conn.execute("BEGIN")
                row = conn.execute(
                    "SELECT id, spot_code, zone, tariff_id, status FROM parking_spots WHERE id = ?",
                    (spot_id,),
                ).fetchone()
                if row is None:
                    raise ValueError(f"Паркувальне місце з ID {spot_id} не знайдено.")

                current_status = row["status"]
                if current_status == target_status:
                    raise ValueError(f"Місце {row['spot_code']} уже перебуває у стані '{target_status}'.")

                allowed = ALLOWED_SPOT_TRANSITIONS.get(current_status, set())
                if target_status not in allowed:
                    raise ValueError(
                        f"Заборонений перехід стану для місця {row['spot_code']}: '{current_status}' -> '{target_status}'."
                    )

                if current_status == "occupied" and target_status == "free":
                    active_sess = conn.execute(
                        "SELECT 1 FROM parking_sessions WHERE spot_id = ? AND status = 'active' LIMIT 1",
                        (spot_id,),
                    ).fetchone()
                    if active_sess is not None:
                        raise ValueError(
                            f"Неможливо звільнити місце {row['spot_code']}, доки є активна сесія (завершіть або скасуйте її через пункт 5)."
                        )

                conn.execute(
                    "UPDATE parking_spots SET status = ? WHERE id = ?",
                    (target_status, spot_id),
                )
                conn.commit()
                return ParkingSpot(
                    id=row["id"],
                    spot_code=row["spot_code"],
                    zone=row["zone"],
                    tariff_id=row["tariff_id"],
                    status=target_status,
                )
            except Exception:
                conn.rollback()
                raise