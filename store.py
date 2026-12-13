"""In-memory repository implementations backed by Python dictionaries."""

from collections.abc import Callable
from typing import Generic, TypeVar

from models import Book, Copy, Loan

T = TypeVar("T")


class DuplicateRecordError(ValueError):
    """Raised when attempting to insert a record whose ID already exists."""


class RecordNotFoundError(KeyError):
    """Raised when attempting to update a record that does not exist."""


class _InMemoryRepository(Generic[T]):
    """Generic dictionary-backed repository keyed by a record identifier."""

    def __init__(self, key_fn: Callable[[T], str]) -> None:
        self._items: dict[str, T] = {}
        self._key_fn = key_fn

    def add(self, item: T) -> T:
        """Store a new record keyed by its ID."""
        key = self._key_fn(item)
        if key in self._items:
            raise DuplicateRecordError(f"Record with ID '{key}' already exists.")
        self._items[key] = item
        return item

    def get(self, item_id: str) -> T | None:
        """Retrieve a record by ID, or return None if it does not exist."""
        return self._items.get(item_id)

    def list(self) -> list[T]:
        """Return all stored records in insertion order."""
        return list(self._items.values())

    def update(self, item: T) -> T:
        """Persist updates to an existing record."""
        key = self._key_fn(item)
        if key not in self._items:
            raise RecordNotFoundError(f"Record with ID '{key}' does not exist.")
        self._items[key] = item
        return item


class BookRepository(_InMemoryRepository[Book]):
    """In-memory repository for Book records keyed by ISBN."""

    def __init__(self) -> None:
        super().__init__(lambda book: book.isbn)


class CopyRepository(_InMemoryRepository[Copy]):
    """In-memory repository for Copy records keyed by copy_id."""

    def __init__(self) -> None:
        super().__init__(lambda copy: copy.copy_id)

    def list_by_isbn(self, isbn: str) -> list[Copy]:
        """Return all physical copies associated with the given ISBN."""
        return [copy for copy in self._items.values() if copy.book.isbn == isbn]


class LoanRepository(_InMemoryRepository[Loan]):
    """In-memory repository for Loan records keyed by loan_id."""

    def __init__(self) -> None:
        super().__init__(lambda loan: loan.loan_id)
