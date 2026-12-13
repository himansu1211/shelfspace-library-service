"""Domain models for the ShelfSpace library lending service."""

from dataclasses import dataclass
from datetime import date


@dataclass
class Book:
    """Represents a book title in the library catalog."""

    title: str
    author: str
    isbn: str


@dataclass
class Copy:
    """Represents a physical copy of a book that can be lent out."""

    copy_id: str
    book: Book
    is_available: bool = True


@dataclass
class Loan:
    """Represents a lending transaction for a specific book copy."""

    loan_id: str
    copy: Copy
    borrower_name: str
    due_date: date
    returned: bool = False
