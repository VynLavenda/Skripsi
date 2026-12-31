from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=5000)


class BatchRequest(BaseModel):
    dataset_id: Literal["d1", "d2", "d3"]
    method: Literal["lexicon_baseline", "model_based"] = "lexicon_baseline"
    model_id: str | None = Field(default=None, max_length=80)
