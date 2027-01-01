"""What people send when they plan a trip together, checked."""

from typing import Annotated, Literal

from pydantic import (
    AfterValidator, BaseModel, Field, StringConstraints, model_validator)

from backend.trip_edits import one_line
from memory.group_store import MAX_MEMBERS

MemberId = Annotated[str, StringConstraints(pattern="^[0-9a-f]{32}$")]
Name = Annotated[str, StringConstraints(
    min_length=1, max_length=40), one_line]


class NewInvite(BaseModel):
    """`name` is what the group calls the owner; a new group needs it."""
    name: Name | None = None


class Joining(BaseModel):
    code: Annotated[str, StringConstraints(max_length=100)]
    name: Name


class Vote(BaseModel):
    option: Annotated[int, Field(ge=0, le=1000)] | None


class Expense(BaseModel):
    """Money one member paid for some of them, split equally.

    A "payment" settles up: money handed straight to one other member.
    """
    kind: Literal["expense", "payment"] = "expense"
    title: Annotated[str, StringConstraints(max_length=80), one_line] = ""
    # Whole rupees.
    amount: Annotated[int, Field(gt=0, le=100_000_000)]
    paid_by: MemberId
    split_between: Annotated[
        list[MemberId], Field(min_length=1, max_length=MAX_MEMBERS),
        AfterValidator(lambda ids: list(dict.fromkeys(ids)))]

    @model_validator(mode="after")
    def _makes_sense(self):
        if self.kind == "expense" and not self.title:
            raise ValueError("Say what it was for")
        if self.kind == "payment" and (
                len(self.split_between) != 1
                or self.split_between[0] == self.paid_by):
            raise ValueError("A payment goes to one other person")
        return self
