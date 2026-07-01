"""Custom exception classes for the Book Library API."""


class BookNotFoundError(Exception):
    """Raised when a book with the given ID does not exist."""

    def __init__(self, book_id: int):
        self.book_id = book_id
        super().__init__(f"Book with ID {book_id} not found.")


class DuplicateISBNError(Exception):
    """Raised when a book with the same ISBN already exists."""

    def __init__(self, isbn: str):
        self.isbn = isbn
        super().__init__(f"A book with ISBN '{isbn}' already exists.")


class InvalidPaginationError(Exception):
    """Raised when pagination parameters are invalid."""

    def __init__(self, message: str):
        super().__init__(message)
