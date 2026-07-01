"""In-memory data store and Book domain model."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Optional


@dataclass
class Book:
    """Domain model representing a book in the library."""

    id: int
    title: str
    author: str
    isbn: str
    genre: str
    published_year: int
    available: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)


class InMemoryBookStore:
    """Thread-safe in-memory store for books (simulates a database)."""

    def __init__(self):
        self._books: Dict[int, Book] = {}
        self._next_id: int = 1
        self._seed_data()

    def _seed_data(self) -> None:
        """Populate the store with sample books on startup."""
        seed_books = [
            ("Clean Code", "Robert C. Martin", "978-0132350884", "Technology", 2008),
            ("The Pragmatic Programmer", "David Thomas", "978-0201616224", "Technology", 1999),
            ("Designing Data-Intensive Applications", "Martin Kleppmann", "978-1449373320", "Technology", 2017),
            ("Atomic Habits", "James Clear", "978-0735211292", "Self-Help", 2018),
            ("Deep Work", "Cal Newport", "978-1455586691", "Self-Help", 2016),
            ("The Hitchhiker's Guide to the Galaxy", "Douglas Adams", "978-0345391803", "Fiction", 1979),
            ("Dune", "Frank Herbert", "978-0441013593", "Science Fiction", 1965),
            ("1984", "George Orwell", "978-0451524935", "Dystopian Fiction", 1949),
            ("The Great Gatsby", "F. Scott Fitzgerald", "978-0743273565", "Classic Fiction", 1925),
            ("Sapiens", "Yuval Noah Harari", "978-0062316097", "Non-Fiction", 2011),
        ]
        for title, author, isbn, genre, year in seed_books:
            book = Book(
                id=self._next_id,
                title=title,
                author=author,
                isbn=isbn,
                genre=genre,
                published_year=year,
            )
            self._books[self._next_id] = book
            self._next_id += 1

    # ─── Read Operations ────────────────────────────────────────────────────

    def get_all(
        self,
        limit: int = 20,
        offset: int = 0,
        genre: Optional[str] = None,
        available: Optional[bool] = None,
    ) -> tuple[List[Book], int]:
        """Return a paginated list of books with optional filters."""
        books = list(self._books.values())

        if genre:
            books = [b for b in books if b.genre.lower() == genre.lower()]
        if available is not None:
            books = [b for b in books if b.available == available]

        total = len(books)
        return books[offset: offset + limit], total

    def get_by_id(self, book_id: int) -> Optional[Book]:
        """Return a single book by ID, or None if not found."""
        return self._books.get(book_id)

    def search(self, query: str, limit: int = 20, offset: int = 0) -> tuple[List[Book], int]:
        """Full-text search across title and author fields."""
        q = query.lower()
        results = [
            b for b in self._books.values()
            if q in b.title.lower() or q in b.author.lower()
        ]
        total = len(results)
        return results[offset: offset + limit], total

    def isbn_exists(self, isbn: str, exclude_id: Optional[int] = None) -> bool:
        """Check if an ISBN already exists, optionally excluding a book ID."""
        for book in self._books.values():
            if book.isbn == isbn and book.id != exclude_id:
                return True
        return False

    # ─── Write Operations ────────────────────────────────────────────────────

    def create(self, title: str, author: str, isbn: str, genre: str, published_year: int) -> Book:
        """Create and store a new book, returning the created record."""
        book = Book(
            id=self._next_id,
            title=title,
            author=author,
            isbn=isbn,
            genre=genre,
            published_year=published_year,
        )
        self._books[self._next_id] = book
        self._next_id += 1
        return book

    def update(self, book_id: int, **fields) -> Optional[Book]:
        """Update allowed fields on an existing book."""
        book = self._books.get(book_id)
        if not book:
            return None
        for key, value in fields.items():
            if value is not None and hasattr(book, key):
                setattr(book, key, value)
        book.updated_at = datetime.utcnow()
        return book

    def delete(self, book_id: int) -> bool:
        """Delete a book by ID. Returns True if deleted, False if not found."""
        if book_id in self._books:
            del self._books[book_id]
            return True
        return False


# Singleton store — shared across the entire app lifecycle
book_store = InMemoryBookStore()
