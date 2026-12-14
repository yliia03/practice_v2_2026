import unittest

from database import DatabaseManager
from models import TariffRule
from services import ParkingService


class TestParkingServiceLogic(unittest.TestCase):
    def setUp(self):
        self.service = ParkingService(db_manager=DatabaseManager(":memory:"))

    def test_calculate_fee_with_discount_strategy(self):
        tariff = TariffRule(id=1, name="Пільговий тариф", hourly_rate=100.0, min_minutes=0)
        fee = self.service.calculate_fee_with_strategy(120, 100.0, tariff)
        self.assertEqual(fee, 160.0)

    def test_normalize_query_text_transliteration_and_spaces(self):
        normalized = self.service._normalize_query_text("  A-01   Зона  ")
        self.assertEqual(normalized, "а-01 зона")