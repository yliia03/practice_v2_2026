from datetime import datetime, timedelta
from pathlib import Path
import shutil
import tempfile
import unittest

from database import DatabaseManager
from models import ParkingSession, ParkingSpot, TariffRule, Vehicle


class TestDatabaseManager(unittest.TestCase):
    def setUp(self):
        self._tmp_dir = tempfile.mkdtemp()
        self._db_path = Path(self._tmp_dir) / "test_parking.db"
        self.db = DatabaseManager(self._db_path)
        self.tariff = self.db.insert_tariff(
            TariffRule(id=0, name="Стандарт", hourly_rate=40.0, min_minutes=60)
        )
        self.spot = self.db.insert_spot(
            ParkingSpot(id=0, spot_code="A-01", zone="Зона А", tariff_id=self.tariff.id, status="free")
        )
        self.vehicle = self.db.insert_vehicle(
            Vehicle(id=0, plate_number="KA 7777 KA", model="Honda", owner_contact="test@example.com")
        )

    def tearDown(self):
        shutil.rmtree(self._tmp_dir, ignore_errors=True)

    def test_session_lifecycle_in_memory_db(self):
        start = datetime(2026, 12, 14, 12, 0, 0)
        end = start + timedelta(hours=2)
        session = ParkingSession(id=0, spot_id=self.spot.id, vehicle_id=self.vehicle.id, start_time=start)

        started = self.db.start_parking_session_tx(session)
        completed, minutes, cost = self.db.finish_parking_session_tx(started.id, end_time=end)

        self.assertEqual(completed.status, "completed")
        self.assertEqual(minutes, 120)
        self.assertEqual(cost, 80.0)
        updated_spot = self.db.get_spot_by_id(self.spot.id)
        self.assertIsNotNone(updated_spot)
        assert updated_spot is not None
        self.assertEqual(updated_spot.status, "free")

    def test_duplicate_spot_code_raises_error_in_db(self):
        with self.assertRaises(Exception):
            self.db.insert_spot(
                ParkingSpot(id=0, spot_code="A-01", zone="Зона А", tariff_id=self.tariff.id, status="free")
            )

    def test_persistence_across_reopen_temp_db(self):
        saved = self.db.insert_tariff(
            TariffRule(id=0, name="Нічний", hourly_rate=25.0, min_minutes=60)
        )

        db2 = DatabaseManager(self._db_path)
        loaded = db2.get_tariff_by_id(saved.id)

        self.assertIsNotNone(loaded)
        assert loaded is not None
        self.assertEqual(loaded.name, "Нічний")