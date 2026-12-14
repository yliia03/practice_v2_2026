from datetime import datetime, timedelta
import unittest

from models import ParkingSession, ParkingSpot, TariffRule, Vehicle


class TestModels(unittest.TestCase):
    def setUp(self):
        self.tariff = TariffRule(id=1, name="Базовий", hourly_rate=50.0, min_minutes=60)
        self.spot = ParkingSpot(id=1, spot_code="a-01", zone="Зона А", tariff_id=1, status="free")
        self.vehicle = Vehicle(id=1, plate_number="  bc 1234 ae ", model="Toyota", owner_contact="+380501112233")

    def test_tariff_calculate_cost(self):
        cost = self.tariff.calculate_cost(75)
        self.assertEqual(cost, 100.0)

    def test_spot_and_vehicle_normalization(self):
        self.spot.occupy()
        self.assertEqual(self.spot.spot_code, "A-01")
        self.assertEqual(self.spot.status, "occupied")
        self.assertEqual(self.vehicle.plate_number, "BC 1234 AE")

    def test_negative_duration_raises_value_error(self):
        with self.assertRaises(ValueError):
            self.tariff.calculate_cost(-5)

    def test_invalid_spot_transition_raises_value_error(self):
        self.spot.occupy()
        with self.assertRaises(ValueError):
            self.spot.set_maintenance(True)

    def test_session_complete_business_rule(self):
        start = datetime(2026, 12, 14, 10, 0, 0)
        end = start + timedelta(minutes=120)
        session = ParkingSession(id=1, spot_id=1, vehicle_id=1, start_time=start)
        total = session.complete(end, self.tariff)
        self.assertEqual(total, 100.0)
        self.assertEqual(session.status, "completed")