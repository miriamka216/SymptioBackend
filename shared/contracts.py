"""Small common schemas; domain-specific contracts belong to their services."""
from datetime import datetime, timezone
from typing import Annotated, Generic, TypeVar
from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, Field, field_validator, model_validator

T = TypeVar('T')
NonNegativeInt = Annotated[int, Field(strict=True, ge=0)]


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PageQuery(BaseModel):
    cursor: str | None = None
    limit: int = Field(default=20, ge=1, le=100)


class Page(BaseModel, Generic[T]):
    items: list[T]
    next_cursor: str | None = None


class Accepted(BaseModel):
    """Extend in the domain with download_id/job_id/generation_id, etc."""
    status: str
    status_url: str = Field(pattern=r'^/api/v1/')


class Cost(BaseModel):
    amount: str | None
    currency: str | None
    status: str
    pricing_id: str | None = None

    @field_validator('amount')
    @classmethod
    def decimal_string(cls, value):
        if value is not None:
            try:
                number = Decimal(value)
                if not number.is_finite() or number < 0 or 'e' in value.lower():
                    raise ValueError('Expected a non-negative decimal string')
            except InvalidOperation as exc:
                raise ValueError('Expected a decimal string') from exc
        return value

    @model_validator(mode='after')
    def known_amount(self):
        if (self.amount is None) != (self.status == 'unknown'):
            raise ValueError('Unknown cost requires null amount')
        if self.amount is not None and not self.currency:
            raise ValueError('Known cost requires currency')
        return self
