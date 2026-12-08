"""
revenue.py
KampusKar - the three vehicle-supply models (report section 4)

    RevenueModel (abstract base class)
      |-- IndependentDriverModel   driver 95%, KampusKar 5% commission
      |-- OwnerPartnershipModel    owner 25%, KampusKar 75% (pays driver and costs)
      |-- CompanyFleetModel        KampusKar 100% (pays all costs)

Every model answers the same question - split(fare) - in its own way (polymorphism).
"""

from abc import ABC, abstractmethod
from decimal import Decimal, ROUND_HALF_UP


def money(value):
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class RevenueModel(ABC):

    NAME = ""
    DEFAULT_PCTS = (0, 0, 100)        # (driver %, owner %, KampusKar %) - each subclass overrides

    def __init__(self, percentages=None):
        driver_pct, owner_pct, company_pct = percentages or self.DEFAULT_PCTS
        if round(driver_pct + owner_pct + company_pct, 2) != 100:
            raise ValueError("The three percentages must add up to 100.")
        # Protected attributes: subclasses use them in split()
        self._driver_pct = Decimal(str(driver_pct))
        self._owner_pct = Decimal(str(owner_pct))
        self._company_pct = Decimal(str(company_pct))

    @abstractmethod
    def explain(self):
        """One sentence describing the arrangement."""

    def split(self, fare):
        """Divide a fare into driver, owner and KampusKar shares (the KampusKar share takes any rounding)."""
        fare = money(fare)
        driver = money(fare * self._driver_pct / 100)
        owner = money(fare * self._owner_pct / 100)
        return {"gross": fare, "driver": driver, "owner": owner, "kampuskar": fare - driver - owner}

    @classmethod
    def set_percentages(cls, driver_pct, owner_pct, company_pct):
        """Load the agreed percentages from the revenue_models table."""
        if round(driver_pct + owner_pct + company_pct, 2) != 100:
            raise ValueError("The three percentages must add up to 100.")
        cls.DEFAULT_PCTS = (float(driver_pct), float(owner_pct), float(company_pct))

    def percentages(self):
        return (float(self._driver_pct), float(self._owner_pct), float(self._company_pct))

    def __str__(self):
        return self.NAME


class IndependentDriverModel(RevenueModel):
    NAME = "Independent"
    DEFAULT_PCTS = (95, 0, 5)

    def explain(self):
        return f"The driver keeps {float(self._driver_pct):g}% and KampusKar takes a {float(self._company_pct):g}% commission."

    def commission_owed(self, cash_fares):
        """Commission a driver owes after collecting these cash fares (settled weekly)."""
        return sum((self.split(f)["kampuskar"] for f in cash_fares), Decimal("0.00"))


class OwnerPartnershipModel(RevenueModel):
    NAME = "Partnership"
    DEFAULT_PCTS = (0, 25, 75)

    def explain(self):
        return (f"The vehicle owner receives {float(self._owner_pct):g}% of fares; KampusKar keeps {float(self._company_pct):g}% "
                "and pays the driver, fuel and maintenance.")

    def monthly_profit(self, fares, expenses):
        """KampusKar's profit from a partnership vehicle after its running costs."""
        kampuskar = sum((self.split(f)["kampuskar"] for f in fares), Decimal("0.00"))
        return kampuskar - money(expenses)


class CompanyFleetModel(RevenueModel):
    NAME = "Company"
    DEFAULT_PCTS = (0, 0, 100)

    def explain(self):
        return "The vehicle belongs to KampusKar, which receives the full fare and pays every cost."

    def monthly_profit(self, fares, expenses):
        return sum((money(f) for f in fares), Decimal("0.00")) - money(expenses)


# Dictionary: model name -> class (used by the factory in Vehicle.from_db_row)
REVENUE_MODELS = {cls.NAME: cls for cls in (IndependentDriverModel, OwnerPartnershipModel, CompanyFleetModel)}
