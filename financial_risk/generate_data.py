"""Generate a reproducible panel of fictional companies."""

from datetime import date
from decimal import Decimal
from random import Random

from .scenarios import FinancialRecord


COMPANY_IDS = ("FICTIONAL_A", "FICTIONAL_B", "FICTIONAL_C")
DATA_YEAR = 2025
DEFAULT_SEED = 42


def generate_financials(seed: int) -> list[FinancialRecord]:
    random = Random(seed)
    records = []
    for company_id in COMPANY_IDS:
        for month in range(1, 13):
            revenue = Decimal(random.randint(80_000, 160_000))
            operating_cost = revenue * random.randint(73, 97) / 100
            records.append(
                FinancialRecord(
                    company_id=company_id,
                    month=date(DATA_YEAR, month, 1),
                    revenue_sgd=revenue,
                    operating_cost_sgd=operating_cost,
                    debt_sgd=Decimal(random.randint(60_000, 200_000)),
                    annual_rate_bps=random.randint(400, 750),
                )
            )
    return records
