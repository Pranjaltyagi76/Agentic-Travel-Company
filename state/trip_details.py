"""Trip details people fill in beside their request: dates, travellers, passport.

What someone picked in a field always beats what the AI read in their words.
"""

from datetime import date, timedelta
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints, model_validator

MAX_DAYS = 30
MAX_TRAVELERS = 9
DEFAULT_PASSPORT = "India"


class TripDetails(BaseModel):
    depart_date: date | None = None
    return_date: date | None = None
    travelers: Annotated[int, Field(ge=1, le=MAX_TRAVELERS)] | None = None
    # Country names only: this goes into a prompt.
    passport: Annotated[str, StringConstraints(
        strip_whitespace=True, min_length=2, max_length=60,
        pattern=r"^[^\W\d_][^\d_\n{}<>:;\"]*$",
    )] | None = None

    @model_validator(mode="after")
    def _dates_make_sense(self):
        if self.return_date and not self.depart_date:
            raise ValueError("A return date needs a leaving date")
        # Yesterday here can still be today where the traveller is.
        if self.depart_date and self.depart_date < date.today() - timedelta(1):
            raise ValueError("The leaving date has passed")
        if self.return_date:
            if self.return_date < self.depart_date:
                raise ValueError("The return date is before the leaving date")
            if self.days > MAX_DAYS:
                raise ValueError(f"Trips can be up to {MAX_DAYS} days long")
        return self

    @property
    def days(self):
        """Length of the trip, counting both the first and last day."""
        if self.return_date:
            return (self.return_date - self.depart_date).days + 1
        return None

    def requirements(self):
        """What was filled in, as the planner's requirements."""
        given = {
            "depart_date": self.depart_date and self.depart_date.isoformat(),
            "days": self.days,
            "travelers": self.travelers,
            "passport": self.passport,
        }
        return {key: value for key, value in given.items() if value}


def clean_date(value):
    """An AI's date as YYYY-MM-DD, or "" if it isn't one or has passed."""
    try:
        found = date.fromisoformat(str(value or "").strip())
    except ValueError:
        return ""
    return "" if found < date.today() - timedelta(1) else found.isoformat()


def travel_month(requirements):
    """"March 2027", or "" when nobody knows when the trip is.

    Web pages give fares by season, not by day, so searching
    for the exact date would find less and miss the cache more.
    """
    when = clean_date((requirements or {}).get("depart_date"))
    return date.fromisoformat(when).strftime("%B %Y") if when else ""
