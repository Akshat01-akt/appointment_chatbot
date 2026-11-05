from typing import Literal

from pydantic import BaseModel, Field


class DeviceIn(BaseModel):
    """A phone or browser asking to receive push messages."""

    token: str = Field(min_length=20, max_length=4096)
    platform: Literal["android", "ios", "web"]


class DeviceOut(BaseModel):
    registered: bool = True
