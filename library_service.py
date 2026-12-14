"""Application service layer enforcing library lending business rules."""

from datetime import date, timedelta
from typing import Protocol
from uuid import uuid4

from models import Book, Copy, Loan


class BookRepositoryProtocol(Protocol):
    """Storage interface required for book lookups."""

    def add(self, book: Book) -> Book: ...
    def get(self, isbn: str) -> Book | None: ...
    def list(self) -> list[Book]: ...


class CopyRepositoryProtocol(Protocol):
    """Storage interface required for copy lookups and availability updates."""

    def add(self, copy: Copy) -> Copy: ...
    def get(self, copy_id: str) -> Copy | None: ...
    def list_by_isbn(self, isbn: str) -> list[Copy]: ...
    def list(self) -> list[Copy]: ...
    def update(self, copy: Copy) -> Copy: ...


class LoanRepositoryProtocol(Protocol):
    """Storage interface required for loan persistence and retrieval."""

    def add(self, loan: Loan) -> Loan: ...
    def get(self, loan_id: str) -> Loan | None: ...
    def list(self) -> list[Loan]: ...
    def update(self, loan: Loan) -> Loan: ...


class LibraryError(Exception):
    """Base exception for domain errors in the library service."""


class BookNotFoundError(LibraryError):
    """Raised when an operation references an ISBN not present in the catalog."""


class NoCopyAvailableError(LibraryError):
    """Raised when no free copy exists for the requested book."""


class LoanNotFoundError(LibraryError):
    """Raised when an operation references an unknown loan ID."""


class LoanAlreadyReturnedError(LibraryError):
    """Raised when attempting to return a loan that was already returned."""


class LibraryService:
    """Coordinates book lending workflows without depending on storage details."""

    DEFAULT_LOAN_DAYS = 14

    def __init__(
        self,
        book_repo: BookRepositoryProtocol,
        copy_repo: CopyRepositoryProtocol,
        loan_repo: LoanRepositoryProtocol,
        loan_days: int = DEFAULT_LOAN_DAYS,
    ) -> None:
        if loan_days <= 0:
            raise ValueError("loan_days must be a positive integer.")
        self._book_repo = book_repo
        self._copy_repo = copy_repo
        self._loan_repo = loan_repo
        self._loan_days = loan_days

    def checkout(
        self,
        isbn: str,
        borrower_name: str,
        checkout_date: date | None = None,
    ) -> Loan:
        """Lend an available copy of the requested book for 14 days."""
        clean_isbn = isbn.strip()
        if not clean_isbn:
            raise ValueError("isbn must not be empty.")

        clean_borrower = borrower_name.strip()
        if not clean_borrower:
            raise ValueError("borrower_name must not be empty.")

        book = self._book_repo.get(clean_isbn)
        if book is None:
            raise BookNotFoundError(f"Book with ISBN '{clean_isbn}' was not found.")

        available_copy = next(
            (copy for copy in self._copy_repo.list_by_isbn(clean_isbn) if copy.is_available),
            None,
        )
        if available_copy is None:
            raise NoCopyAvailableError(
                f"No available copies for '{book.title}' (ISBN '{clean_isbn}')."
            )

        available_copy.is_available = False
        self._copy_repo.update(available_copy)

        issued_on = checkout_date if checkout_date is not None else date.today()
        loan = Loan(
            loan_id=f"loan-{uuid4().hex[:8]}",
            copy=available_copy,
            borrower_name=clean_borrower,
            due_date=issued_on + timedelta(days=self._loan_days),
            returned=False,
        )
        return self._loan_repo.add(loan)

    def return_copy(self, loan_id: str) -> Loan:
        """Mark an active loan as returned and make its copy available again."""
        loan = self.get_loan(loan_id)

        if loan.returned:
            raise LoanAlreadyReturnedError(f"Loan '{loan_id}' has already been returned.")

        loan.returned = True
        loan.copy.is_available = True
        self._copy_repo.update(loan.copy)
        return self._loan_repo.update(loan)

    def get_loan(self, loan_id: str) -> Loan:
        """Retrieve a loan by ID, raising LoanNotFoundError if missing."""
        loan = self._loan_repo.get(loan_id)
        if loan is None:
            raise LoanNotFoundError(f"Loan '{loan_id}' was not found.")
        return loan

    def list_books(self) -> list[Book]:
        """Return all books currently registered in the catalog."""
        return self._book_repo.list()

    @staticmethod
    def _score_book(book: Book, needle: str) -> int:
        """Compute relevance score for a normalized lowercase search query."""
        score = 0
        title_lower = book.title.casefold()
        author_lower = book.author.casefold()

        if title_lower == needle:
            score += 10
        elif needle in title_lower:
            score += 5

        if needle in author_lower:
            score += 3

        return score

    def search_books(self, query: str, limit: int = 10) -> list[Book]:
        """Search books by title/author relevance and return up to `limit` results."""
        if limit <= 0:
            raise ValueError("limit must be a positive integer.")

        needle = query.strip().casefold()
        if not needle:
            return []

        scored = [
            (score, book)
            for book in self._book_repo.list()
            if (score := self._score_book(book, needle)) > 0
        ]
        ranked = sorted(scored, key=lambda entry: entry[0], reverse=True)
        return [book for _, book in ranked[:limit]]

    def list_overdue(self, today: date | None = None) -> list[Loan]:
        """Return all unreturned loans whose due date is strictly before today."""
        reference_date = today if today is not None else date.today()
        return [
            loan
            for loan in self._loan_repo.list()
            if not loan.returned and loan.due_date < reference_date
        ]
