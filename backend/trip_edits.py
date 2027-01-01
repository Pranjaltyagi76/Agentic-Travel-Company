"""Changes people make to a saved trip themselves, without the agents.

Each function takes a plan and returns a changed copy. Nothing here calls an
AI or a search, so edits are free and have no daily limit.
"""

from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, model_validator
from pydantic import BeforeValidator

from agents.budget_agent import reconcile_budget

MAX_PLACES = 8
MAX_PACKING = 80


def _one_line(value):
    # Postgres can't hold NUL, and every field is shown as one paragraph.
    if isinstance(value, str):
        return " ".join(value.replace("\0", "").split())
    return value


one_line = BeforeValidator(_one_line)
Words = Annotated[str, StringConstraints(max_length=300), one_line]
Place = Annotated[str, StringConstraints(min_length=1, max_length=80), one_line]


class DayPlan(BaseModel):
    """One day, whole: what is left out is removed from the day."""
    breakfast: Words = ""
    morning_activity: Words = ""
    lunch: Words = ""
    afternoon_activity: Words = ""
    dinner: Words = ""
    places: Annotated[list[Place], Field(max_length=MAX_PLACES)] = []

    @model_validator(mode="after")
    def _not_empty(self):
        if not any(value for key, value in self if key != "places"):
            raise ValueError("A day needs at least one thing to do")
        return self


class Choice(BaseModel):
    """Which of the listed flights or hotels to count in the total."""
    kind: Literal["flight", "hotel"]
    option: Annotated[int, Field(ge=0)]


class PackingItem(BaseModel):
    name: Annotated[str, StringConstraints(
        min_length=1, max_length=80), one_line]
    packed: bool = False


class PackingList(BaseModel):
    items: Annotated[list[PackingItem], Field(max_length=MAX_PACKING)]


class CantEdit(Exception):
    """The plan doesn't have what was to be changed."""


def edit_day(plan, number, day):
    """Replace day `number`, counting from 1 in the order they're shown."""
    days = list(plan.get("itinerary") or [])
    if not 1 <= number <= len(days):
        raise CantEdit("This plan has no such day")
    days[number - 1] = {
        "day": days[number - 1].get("day") or number, **day.model_dump()}
    return {**plan, "itinerary": days, "edited": True}


def choose(plan, choice):
    """Work the total out from a different flight or hotel."""
    kind = choice.kind
    options = plan.get(f"{kind}_options") or []
    price = "estimated_price" if kind == "flight" else "price_per_night"
    if (choice.option >= len(options)
            or plan.get(f"{kind}_source") == "Dummy"
            or not options[choice.option].get(price)):
        raise CantEdit(f"This {kind} can't be counted in the total")
    chosen = {**(plan.get("chosen") or {}), kind: choice.option}
    return {
        **plan,
        "chosen": chosen,
        "edited": True,
        "budget_report": reconcile_budget(
            plan.get("budget_report"), plan.get("extracted_requirements"),
            plan.get("flight_options"), plan.get("hotel_options"), chosen),
    }
