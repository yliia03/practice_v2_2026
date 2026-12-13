from abc import ABC, abstractmethod
import math


class TariffStrategy(ABC):

    @abstractmethod
    def calculate_cost(self, duration_minutes: int, hourly_rate: float) -> float:
        raise NotImplementedError


class HourlyStandardStrategy(TariffStrategy):

    def calculate_cost(self, duration_minutes: int, hourly_rate: float) -> float:
        if duration_minutes <= 0:
            return 0.0
        hours = math.ceil(duration_minutes / 60)
        return round(hours * hourly_rate, 2)


class MinimumFirstHourStrategy(TariffStrategy):

    def __init__(self, min_minutes: int = 60) -> None:
        self.min_minutes = min_minutes

    def calculate_cost(self, duration_minutes: int, hourly_rate: float) -> float:
        if duration_minutes <= 0:
            return 0.0
        billable_minutes = max(duration_minutes, self.min_minutes)
        hours = math.ceil(billable_minutes / 60)
        return round(hours * hourly_rate, 2)


class DiscountedRateStrategy(TariffStrategy):

    def __init__(self, discount_percent: float = 20.0) -> None:
        self.discount_percent = discount_percent

    def calculate_cost(self, duration_minutes: int, hourly_rate: float) -> float:
        base_cost = HourlyStandardStrategy().calculate_cost(duration_minutes, hourly_rate)
        final_cost = base_cost * (1.0 - self.discount_percent / 100.0)
        return round(max(final_cost, 0.0), 2)


class TariffCalculator:

    def __init__(self, strategy: TariffStrategy) -> None:
        self._strategy = strategy

    def set_strategy(self, strategy: TariffStrategy) -> None:
        self._strategy = strategy

    def calculate(self, duration_minutes: int, hourly_rate: float) -> float:
        return self._strategy.calculate_cost(duration_minutes, hourly_rate)