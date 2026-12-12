"""Shared identity and layout fields for Studio documents."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat, StringConstraints

Id = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,39}$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class StudioModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Device(StudioModel):
    id: Id
    name: Name
    kind: Literal["router", "endpoint"] = "router"
    x: FiniteFloat = Field(ge=-100_000, le=100_000)
    y: FiniteFloat = Field(ge=-100_000, le=100_000)
