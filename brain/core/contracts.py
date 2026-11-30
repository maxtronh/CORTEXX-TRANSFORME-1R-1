"""Bounded request/response contracts for the Scientific Brain. All external input enters through the pydantic models here. Lengths, formats and enum values are constrained so downstream components can trust their types."""

from __future__ import annotations

import re
from datetime import date, datetime
from enum import Enum
from typing import Any, TypeAlias, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROJECT_ID_PATTERN = "^[0-9]{2}-[a-z][a-z0-9-]{1,48}$"
MAX_QUESTION_LENGTH = 2000
MAX_TOP_K = 20
MAX_TOOL_NAME_LENGTH = 64

JsonPrimitive = Union[str, int, float, bool, None]
JsonValue: TypeAlias = Union[JsonPrimitive, list["JsonValue"], dict[str, "JsonValue"]]


class PrivacyLevel(str, Enum):
    """Handling class for a query context (privacy increases down the enum)."""

    PUBLIC = "public"
    INTERNAL = "internal"
    SENSITIVE = "sensitive"
    RESTRICTED = "restricted"


class Capability(str, Enum):
    """Registered brain capabilities. Add routes, not ad-hoc strings."""

    GENERAL_QA = "general_qa"
    DOCUMENT_QA = "document_qa"
    WILDFIRE_DETECT = "wildfire_detect"


class QueryContext(BaseModel):
    """Per-query context supplied by the calling project."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    project_id: str = Field(..., pattern=PROJECT_ID_PATTERN)
    privacy: PrivacyLevel = PrivacyLevel.INTERNAL
    allow_tools: list[str] = Field(default_factory=list)
    provenance_required: bool = True
    max_evidence: int = Field(default=5, ge=1, le=50)

    @field_validator("allow_tools")
    @classmethod
    def _validate_tool_names(cls, value: list[str]) -> list[str]:
        for name in value:
            if not name or len(name) > MAX_TOOL_NAME_LENGTH:
                raise ValueError(f"tool name must be 1-{MAX_TOOL_NAME_LENGTH} chars")
        return value


class QueryRequest(BaseModel):
    """A bounded natural-language question plus its context."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str = Field(..., min_length=1, max_length=MAX_QUESTION_LENGTH)
    capability: Capability
    context: QueryContext
    top_k: int = Field(default=5, ge=1, le=MAX_TOP_K)

    @field_validator("question")
    @classmethod
    def _non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be blank")
        return value.strip()


def to_json_value(value: Any) -> JsonValue:
    """Convert dataclasses, models, enums, dates and containers to JSON values. Used for canonical hashing and serialization. It never emits raw objects."""
    if isinstance(value, Enum):
        return value.value
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (list, tuple)):
        return [to_json_value(v) for v in value]
    if isinstance(value, dict):
        return {str(k): to_json_value(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        return to_json_value(value.model_dump())
    if hasattr(value, "__dict__"):
        return to_json_value(vars(value))
    raise TypeError(f"Cannot convert {type(value).__name__} to JSON value")
