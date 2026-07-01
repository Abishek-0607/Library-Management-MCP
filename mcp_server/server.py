"""
Book Library MCP Server
=======================
Exposes the Book Library API as MCP tools so any LLM client
(Claude, GPT, etc.) can interact with books via natural language.

Transport : Streamable HTTP (multi-client, containerisation-ready)
Framework : FastMCP (Python MCP SDK)
Naming    : book_mcp  ← follows {service}_mcp convention
"""

import json
import logging
import os
import sys
from enum import Enum
from typing import Optional

import httpx
from mcp.server.fastmcp import FastMCP
from pydantic import BaseModel, ConfigDict, Field, field_validator

# ─── Logging ──────────────────────────────────────────────────────────────────
# stdio servers must NOT log to stdout — use stderr
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    stream=sys.stderr,
)
logger = logging.getLogger("book_mcp")


# ─── Configuration ────────────────────────────────────────────────────────────

API_BASE_URL = os.getenv("BOOK_API_BASE_URL", "http://localhost:8000/api/v1")
API_TIMEOUT = float(os.getenv("BOOK_API_TIMEOUT", "10.0"))
MCP_HOST = os.getenv("MCP_HOST", "0.0.0.0")
MCP_PORT = int(os.getenv("MCP_PORT", "9000"))


# ─── MCP Server Instance ──────────────────────────────────────────────────────

mcp = FastMCP(
    "book_mcp",
    instructions=(
        "You are connected to a Book Library API. "
        "Use these tools to list, search, create, update, and delete books. "
        "Always paginate large result sets and handle errors gracefully."
    ),
    host=MCP_HOST,
    port=MCP_PORT,
)


# ─── Shared HTTP Client ───────────────────────────────────────────────────────

def _get_client() -> httpx.AsyncClient:
    """Return a configured async HTTP client for the Book API."""
    return httpx.AsyncClient(
        base_url=API_BASE_URL,
        timeout=API_TIMEOUT,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )


# ─── Shared Error Handler ──────────────────────────────────────────────────────

def _handle_api_error(e: Exception, context: str) -> str:
    """
    Convert API/network errors into clear, actionable MCP error strings.
    Never expose raw stack traces to the LLM client.
    """
    if isinstance(e, httpx.HTTPStatusError):
        code = e.response.status_code
        try:
            body = e.response.json()
            detail = body.get("detail", "No detail provided.")
        except Exception:
            detail = e.response.text or "No response body."

        error_map = {
            400: f"Bad request — {detail}. Check your input parameters.",
            404: f"Not found — {detail}. Verify the book ID or search query.",
            409: f"Conflict — {detail}. This ISBN may already exist.",
            422: f"Validation error — {detail}. Ensure all required fields are correct.",
            500: "The Book API encountered an internal error. Try again shortly.",
        }
        msg = error_map.get(code, f"API returned HTTP {code}: {detail}")
        logger.error("[%s] HTTP %d: %s", context, code, detail)
        return f"Error: {msg}"

    if isinstance(e, httpx.TimeoutException):
        logger.error("[%s] Request timed out.", context)
        return "Error: The request timed out. The API may be temporarily unavailable."

    if isinstance(e, httpx.ConnectError):
        logger.error("[%s] Could not connect to API at %s", context, API_BASE_URL)
        return (
            f"Error: Cannot connect to the Book API at {API_BASE_URL}. "
            "Ensure the API container is running."
        )

    logger.exception("[%s] Unexpected error: %s", context, e)
    return f"Error: An unexpected error occurred — {type(e).__name__}."


# ─── Response Format Enum ─────────────────────────────────────────────────────

class ResponseFormat(str, Enum):
    """Output format for tool responses."""
    MARKDOWN = "markdown"
    JSON = "json"


# ─── Pydantic Input Models ────────────────────────────────────────────────────

class ListBooksInput(BaseModel):
    """Input parameters for listing books with pagination and filters."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    limit: int = Field(default=20, ge=1, le=100, description="Max books to return (1–100)")
    offset: int = Field(default=0, ge=0, description="Number of books to skip for pagination")
    genre: Optional[str] = Field(default=None, max_length=100, description="Filter by genre (e.g. 'Technology', 'Fiction')")
    available: Optional[bool] = Field(default=None, description="Filter by availability: true=available, false=borrowed")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN, description="'markdown' for readable output, 'json' for structured data")


class SearchBooksInput(BaseModel):
    """Input parameters for searching books by title or author."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    query: str = Field(..., min_length=1, max_length=255, description="Search text matched against title and author")
    limit: int = Field(default=20, ge=1, le=100, description="Max results to return")
    offset: int = Field(default=0, ge=0, description="Results to skip for pagination")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class GetBookInput(BaseModel):
    """Input for fetching a single book by ID."""

    model_config = ConfigDict(extra="forbid")

    book_id: int = Field(..., ge=1, description="Unique integer ID of the book")
    response_format: ResponseFormat = Field(default=ResponseFormat.MARKDOWN)


class CreateBookInput(BaseModel):
    """Input for creating a new book entry."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    title: str = Field(..., min_length=1, max_length=255, description="Book title")
    author: str = Field(..., min_length=1, max_length=255, description="Full name of the author")
    isbn: str = Field(..., description="ISBN-10 or ISBN-13 (e.g. '978-0132350884')")
    genre: str = Field(..., min_length=1, max_length=100, description="Genre (e.g. 'Technology', 'Fiction')")
    published_year: int = Field(..., ge=1000, le=2100, description="Year of publication")

    @field_validator("isbn")
    @classmethod
    def validate_isbn_format(cls, v: str) -> str:
        cleaned = v.replace("-", "").replace(" ", "")
        if not cleaned.isdigit() or len(cleaned) not in (10, 13):
            raise ValueError("ISBN must contain exactly 10 or 13 digits.")
        return v


class UpdateBookInput(BaseModel):
    """Input for partially updating a book (all fields optional)."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    book_id: int = Field(..., ge=1, description="ID of the book to update")
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    author: Optional[str] = Field(default=None, min_length=1, max_length=255)
    genre: Optional[str] = Field(default=None, min_length=1, max_length=100)
    published_year: Optional[int] = Field(default=None, ge=1000, le=2100)
    available: Optional[bool] = Field(default=None, description="Set availability status")


class DeleteBookInput(BaseModel):
    """Input for deleting a book by ID."""

    model_config = ConfigDict(extra="forbid")

    book_id: int = Field(..., ge=1, description="ID of the book to permanently delete")


# ─── Response Formatters ──────────────────────────────────────────────────────

def _format_book_markdown(book: dict) -> str:
    """Render a single book dict as human-readable Markdown."""
    status = "✅ Available" if book.get("available") else "❌ Borrowed"
    return (
        f"**{book['title']}** (ID: {book['id']})\n"
        f"- Author       : {book['author']}\n"
        f"- Genre        : {book['genre']}\n"
        f"- Published    : {book['published_year']}\n"
        f"- ISBN         : {book['isbn']}\n"
        f"- Status       : {status}\n"
    )


def _format_paginated_markdown(data: dict, label: str) -> str:
    """Render a paginated list response as Markdown."""
    items = data.get("items", [])
    if not items:
        return f"No {label} found matching your criteria."

    lines = [
        f"### {label} ({data['count']} of {data['total']} total)\n",
        *(f"{i+1}. {_format_book_markdown(b)}" for i, b in enumerate(items)),
    ]
    if data.get("has_more"):
        lines.append(f"\n> ℹ️ More results available. Use `offset={data['next_offset']}` to fetch the next page.")
    return "\n".join(lines)


# ─── MCP Tools ────────────────────────────────────────────────────────────────

@mcp.tool(
    name="book_list"
)
async def book_list(params: ListBooksInput) -> str:
    """
    List books from the library with optional filters and pagination.

    Supports filtering by genre and availability. Returns paginated results
    with metadata to enable the caller to fetch subsequent pages.

    Args:
        params (ListBooksInput):
            - limit (int): Max results per page (default 20, max 100)
            - offset (int): Skip N results for pagination (default 0)
            - genre (str, optional): Filter by genre name
            - available (bool, optional): Filter by availability
            - response_format (str): 'markdown' or 'json'

    Returns:
        str: Paginated book list in requested format, or an error message.
    """
    query_params = {"limit": params.limit, "offset": params.offset}
    if params.genre:
        query_params["genre"] = params.genre
    if params.available is not None:
        query_params["available"] = str(params.available).lower()

    try:
        async with _get_client() as client:
            response = await client.get("/books/", params=query_params)
            response.raise_for_status()
            data = response.json()

        logger.info("book_list | total=%d offset=%d", data["total"], params.offset)

        if params.response_format == ResponseFormat.JSON:
            return json.dumps(data, indent=2)
        return _format_paginated_markdown(data, "Books")

    except Exception as e:
        return _handle_api_error(e, "book_list")


@mcp.tool(
    name="book_search"
)
async def book_search(params: SearchBooksInput) -> str:
    """
    Search books by matching a query string against title and author fields.

    Args:
        params (SearchBooksInput):
            - query (str): Text to search for in title or author
            - limit (int): Max results (default 20, max 100)
            - offset (int): Pagination offset (default 0)
            - response_format (str): 'markdown' or 'json'

    Returns:
        str: Matching books in requested format, or an error message.
    """
    try:
        async with _get_client() as client:
            response = await client.get("/books/search", params={
                "q": params.query,
                "limit": params.limit,
                "offset": params.offset,
            })
            response.raise_for_status()
            data = response.json()

        logger.info("book_search | query='%s' total=%d", params.query, data["total"])

        if params.response_format == ResponseFormat.JSON:
            return json.dumps(data, indent=2)
        return _format_paginated_markdown(data, f"Search results for '{params.query}'")

    except Exception as e:
        return _handle_api_error(e, "book_search")


@mcp.tool(
    name="book_get"
)
async def book_get(params: GetBookInput) -> str:
    """
    Retrieve full details of a single book by its unique integer ID.

    Args:
        params (GetBookInput):
            - book_id (int): The unique ID of the book to retrieve
            - response_format (str): 'markdown' or 'json'

    Returns:
        str: Book details in requested format, or a 404 error message.
    """
    try:
        async with _get_client() as client:
            response = await client.get(f"/books/{params.book_id}")
            response.raise_for_status()
            data = response.json()

        logger.info("book_get | id=%d title='%s'", params.book_id, data["title"])

        if params.response_format == ResponseFormat.JSON:
            return json.dumps(data, indent=2)
        return _format_book_markdown(data)

    except Exception as e:
        return _handle_api_error(e, f"book_get(id={params.book_id})")


@mcp.tool(
    name="book_create"
)
async def book_create(params: CreateBookInput) -> str:
    """
    Add a new book to the library. ISBN must be unique across the entire collection.

    Args:
        params (CreateBookInput):
            - title (str): Book title (required)
            - author (str): Author full name (required)
            - isbn (str): ISBN-10 or ISBN-13 (required, must be unique)
            - genre (str): Genre category (required)
            - published_year (int): Year published (required, 1000–2100)

    Returns:
        str: The created book details in Markdown, or an error message.
    """
    try:
        payload = params.model_dump()
        async with _get_client() as client:
            response = await client.post("/books/", json=payload)
            response.raise_for_status()
            data = response.json()

        logger.info("book_create | id=%d title='%s'", data["id"], data["title"])
        return f"✅ Book created successfully!\n\n{_format_book_markdown(data)}"

    except Exception as e:
        return _handle_api_error(e, "book_create")


@mcp.tool(
    name="book_update"
)
async def book_update(params: UpdateBookInput) -> str:
    """
    Partially update an existing book. Only the fields you provide will change.

    Args:
        params (UpdateBookInput):
            - book_id (int): ID of the book to update (required)
            - title (str, optional): New title
            - author (str, optional): New author
            - genre (str, optional): New genre
            - published_year (int, optional): New publication year
            - available (bool, optional): Update availability status

    Returns:
        str: Updated book details in Markdown, or an error message.
    """
    try:
        book_id = params.book_id
        update_payload = params.model_dump(exclude={"book_id"}, exclude_none=True)

        if not update_payload:
            return "Error: No fields provided to update. Supply at least one field to change."

        async with _get_client() as client:
            response = await client.patch(f"/books/{book_id}", json=update_payload)
            response.raise_for_status()
            data = response.json()

        logger.info("book_update | id=%d fields=%s", book_id, list(update_payload.keys()))
        return f"✅ Book updated successfully!\n\n{_format_book_markdown(data)}"

    except Exception as e:
        return _handle_api_error(e, f"book_update(id={params.book_id})")


@mcp.tool(
    name="book_delete"
)
async def book_delete(params: DeleteBookInput) -> str:
    """
    Permanently delete a book from the library by its ID.

    ⚠️ This operation is irreversible. The book cannot be recovered after deletion.

    Args:
        params (DeleteBookInput):
            - book_id (int): ID of the book to permanently delete

    Returns:
        str: Confirmation message, or an error message if not found.
    """
    try:
        async with _get_client() as client:
            response = await client.delete(f"/books/{params.book_id}")
            response.raise_for_status()

        logger.info("book_delete | id=%d", params.book_id)
        return f"✅ Book with ID {params.book_id} has been permanently deleted."

    except Exception as e:
        return _handle_api_error(e, f"book_delete(id={params.book_id})")


# ─── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    logger.info("Starting Book MCP Server on %s:%d", MCP_HOST, MCP_PORT)
    mcp.run(transport="sse")
