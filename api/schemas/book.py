"""Pydantic schemas for request validation and API response serialization."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


# ─── Request Schemas ──────────────────────────────────────────────────────────

class BookCreateRequest(BaseModel):
    """Schema for creating a new book."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(..., min_length=1, max_length=255, description="Title of the book")
    author: str = Field(..., min_length=1, max_length=255, description="Full name of the author")
    isbn: str = Field(..., description="ISBN-13 identifier (e.g. 978-0132350884)")
    genre: str = Field(..., min_length=1, max_length=100, description="Genre of the book")
    published_year: int = Field(..., ge=1000, le=2100, description="Year the book was published")

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, v: str) -> str:
        cleaned = v.replace("-", "").replace(" ", "")
        if not cleaned.isdigit() or len(cleaned) not in (10, 13):
            raise ValueError("ISBN must be a valid 10 or 13 digit number.")
        return v.strip()


class BookUpdateRequest(BaseModel):
    """Schema for partially updating an existing book (all fields optional)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: Optional[str] = Field(None, min_length=1, max_length=255)
    author: Optional[str] = Field(None, min_length=1, max_length=255)
    genre: Optional[str] = Field(None, min_length=1, max_length=100)
    published_year: Optional[int] = Field(None, ge=1000, le=2100)
    available: Optional[bool] = Field(None, description="Whether the book is available for borrowing")


# ─── Response Schemas ─────────────────────────────────────────────────────────

class BookResponse(BaseModel):
    """Schema for a single book response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    author: str
    isbn: str
    genre: str
    published_year: int
    available: bool
    created_at: datetime
    updated_at: datetime


class PaginatedBooksResponse(BaseModel):
    """Schema for a paginated list of books."""

    total: int = Field(..., description="Total number of matching records")
    count: int = Field(..., description="Number of records returned in this page")
    offset: int = Field(..., description="Number of records skipped")
    has_more: bool = Field(..., description="Whether more records exist beyond this page")
    next_offset: Optional[int] = Field(None, description="Offset to use for the next page")
    items: List[BookResponse]


class ErrorResponse(BaseModel):
    """Schema for structured error responses."""

    error: str
    detail: str
    status_code: int
