"""Book API router — CRUD endpoints with structured error handling."""

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, status

from api.exceptions import BookNotFoundError, DuplicateISBNError, InvalidPaginationError
from api.models.book import book_store
from api.schemas.book import (
    BookCreateRequest,
    BookResponse,
    BookUpdateRequest,
    PaginatedBooksResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/books", tags=["Books"])


def _build_paginated_response(items, total: int, offset: int, limit: int) -> PaginatedBooksResponse:
    """Shared helper to construct a consistent paginated response."""
    count = len(items)
    has_more = total > offset + count
    next_offset = offset + count if has_more else None
    return PaginatedBooksResponse(
        total=total,
        count=count,
        offset=offset,
        has_more=has_more,
        next_offset=next_offset,
        items=[BookResponse.model_validate(b) for b in items],
    )


# ─── List / Search ────────────────────────────────────────────────────────────

@router.get("/", response_model=PaginatedBooksResponse, summary="List all books")
async def list_books(
    limit: int = Query(default=20, ge=1, le=100, description="Max records to return"),
    offset: int = Query(default=0, ge=0, description="Records to skip"),
    genre: Optional[str] = Query(default=None, description="Filter by genre"),
    available: Optional[bool] = Query(default=None, description="Filter by availability"),
):
    """Return a paginated list of all books with optional filters."""
    try:
        books, total = book_store.get_all(limit=limit, offset=offset, genre=genre, available=available)
        logger.info("Listed books | limit=%d offset=%d total=%d", limit, offset, total)
        return _build_paginated_response(books, total, offset, limit)
    except InvalidPaginationError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error listing books: %s", e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")


@router.get("/search", response_model=PaginatedBooksResponse, summary="Search books by title or author")
async def search_books(
    q: str = Query(..., min_length=1, description="Search query"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    """Search books by matching title or author against the query string."""
    try:
        books, total = book_store.search(query=q, limit=limit, offset=offset)
        logger.info("Search books | q='%s' total=%d", q, total)
        return _build_paginated_response(books, total, offset, limit)
    except Exception as e:
        logger.exception("Unexpected error searching books: %s", e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")


# ─── Single Book ──────────────────────────────────────────────────────────────

@router.get("/{book_id}", response_model=BookResponse, summary="Get a book by ID")
async def get_book(book_id: int):
    """Return a single book by its unique ID."""
    try:
        book = book_store.get_by_id(book_id)
        if not book:
            raise BookNotFoundError(book_id)
        return BookResponse.model_validate(book)
    except BookNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error fetching book %d: %s", book_id, e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")


# ─── Create ───────────────────────────────────────────────────────────────────

@router.post("/", response_model=BookResponse, status_code=status.HTTP_201_CREATED, summary="Add a new book")
async def create_book(payload: BookCreateRequest):
    """Create a new book entry. ISBN must be unique."""
    try:
        if book_store.isbn_exists(payload.isbn):
            raise DuplicateISBNError(payload.isbn)

        book = book_store.create(
            title=payload.title,
            author=payload.author,
            isbn=payload.isbn,
            genre=payload.genre,
            published_year=payload.published_year,
        )
        logger.info("Created book id=%d title='%s'", book.id, book.title)
        return BookResponse.model_validate(book)
    except DuplicateISBNError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error creating book: %s", e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")


# ─── Update ───────────────────────────────────────────────────────────────────

@router.patch("/{book_id}", response_model=BookResponse, summary="Update a book")
async def update_book(book_id: int, payload: BookUpdateRequest):
    """Partially update an existing book. Only provided fields are changed."""
    try:
        if not book_store.get_by_id(book_id):
            raise BookNotFoundError(book_id)

        book = book_store.update(book_id, **payload.model_dump(exclude_none=True))
        logger.info("Updated book id=%d", book_id)
        return BookResponse.model_validate(book)
    except BookNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error updating book %d: %s", book_id, e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")


# ─── Delete ───────────────────────────────────────────────────────────────────

@router.delete("/{book_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a book")
async def delete_book(book_id: int):
    """Permanently delete a book by its ID."""
    try:
        deleted = book_store.delete(book_id)
        if not deleted:
            raise BookNotFoundError(book_id)
        logger.info("Deleted book id=%d", book_id)
    except BookNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except Exception as e:
        logger.exception("Unexpected error deleting book %d: %s", book_id, e)
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Internal server error.")
