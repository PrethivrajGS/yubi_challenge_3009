from pydantic import BaseModel, ConfigDict, Field


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    speaker: str = Field(max_length=24)
    text: str = Field(max_length=4096)


class Call(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    call_id: str = Field(pattern=r"^[A-Za-z][A-Za-z0-9_-]{0,79}$")
    conversation: list[Turn] = Field(default_factory=list, max_length=100)
