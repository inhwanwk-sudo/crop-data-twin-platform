"""Request bodies of the notification API (API spec Core v1.26 section 15; WO-211, FR-PLAN-06, ADR-0086).

The subscription values are bearer secrets of a device: validation errors never echo the input (the global handler
drops values), and nothing here is logged.
"""
import re
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.integrations.webpush import is_allowed_push_endpoint

MAX_ENDPOINT_LENGTH = 2048
MAX_KEY_LENGTH = 512
_KEY_RE = re.compile(r"^[A-Za-z0-9_\-+/=]+$")

Key = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_KEY_LENGTH)]


class SubscribeBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_ENDPOINT_LENGTH)]
    p256dh_key: Key
    auth_key: Key

    @field_validator("endpoint")
    @classmethod
    def _https_url(cls, v: str) -> str:
        if not is_allowed_push_endpoint(v):  # ADR-0176 section 1: https + public host name, nothing is fetched here
            raise ValueError("endpoint must be an https URL of a public host name")
        return v

    @field_validator("p256dh_key", "auth_key")
    @classmethod
    def _base64url(cls, v: str) -> str:
        if not _KEY_RE.fullmatch(v):
            raise ValueError("key must be base64/base64url text")
        return v
