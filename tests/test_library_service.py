"""Unit tests for ShelfSpace repositories and LibraryService."""

from datetime import date, timedelta

import pytest

from library_service import (
    BookNotFoundError,
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from models import Book, Copy, Loan
from store import (
    BookRepository,
    CopyRepository,
    DuplicateRecordError,
    LoanRepository,
    RecordNotFoundError,
)


def make_service() -> tuple[BookRepository, CopyRepository, LoanRepository, LibraryService]:
    """Create fresh in-memory repositories and a LibraryService instance."""
    book_repo = BookRepository()
    copy_repo = CopyRepository()
    loan_repo = LoanRepository()
    service = LibraryService(book_repo=book_repo, copy_repo=copy_repo, loan_repo=loan_repo)
    return book_repo, copy_repo, loan_repo, service


class TestRepositories:
    """Tests for dictionary-backed repositories in store.py."""

    def test_book_repository_add_get_list(self) -> None:
        repo = BookRepository()
        book = Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884")
        repo.add(book)

        assert repo.get("978-0132350884") == book
        assert repo.get("missing") is None
        assert repo.list() == [book]

    def test_book_repository_rejects_duplicate_isbn(self) -> None:
        repo = BookRepository()
        book = Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884")
        repo.add(book)

        with pytest.raises(DuplicateRecordError):
            repo.add(book)

    def test_copy_repository_list_by_isbn_and_update(self) -> None:
        copy_repo = CopyRepository()
        book_a = Book(title="Refactoring", author="Martin Fowler", isbn="978-0134757599")
        book_b = Book(title="DDD", author="Eric Evans", isbn="978-0321125217")
        copy_1 = Copy(copy_id="c1", book=book_a)
        copy_2 = Copy(copy_id="c2", book=book_b)
        copy_repo.add(copy_1)
        copy_repo.add(copy_2)

        assert copy_repo.list_by_isbn("978-0134757599") == [copy_1]
        assert copy_repo.list_by_isbn("unknown") == []

        copy_1.is_available = False
        copy_repo.update(copy_1)
        stored = copy_repo.get("c1")
        assert stored is not None
        assert stored.is_available is False

    def test_loan_repository_update_missing_raises(self) -> None:
        loan_repo = LoanRepository()
        book = Book(title="Clean Architecture", author="Robert C. Martin", isbn="978-0134494166")
        copy = Copy(copy_id="c1", book=book)
        loan = Loan(
            loan_id="loan-missing",
            copy=copy,
            borrower_name="Alice",
            due_date=date(2026, 1, 15),
        )

        with pytest.raises(RecordNotFoundError):
            loan_repo.update(loan)


class TestLibraryServiceCheckout:
    """Tests for LibraryService.checkout."""

    def test_checkout_success_marks_copy_unavailable_and_sets_due_date(self) -> None:
        book_repo, copy_repo, loan_repo, service = make_service()
        book = Book(
            title="Designing Data-Intensive Applications",
            author="Martin Kleppmann",
            isbn="978-1449373320",
        )
        copy = Copy(copy_id="copy-1", book=book, is_available=True)
        book_repo.add(book)
        copy_repo.add(copy)

        checkout_day = date(2026, 12, 1)
        loan = service.checkout("978-1449373320", "  Aarav Sharma  ", checkout_date=checkout_day)

        assert loan.borrower_name == "Aarav Sharma"
        assert loan.copy.copy_id == "copy-1"
        assert loan.copy.is_available is False
        assert loan.returned is False
        assert loan.due_date == checkout_day + timedelta(days=14)
        assert loan_repo.get(loan.loan_id) == loan

    def test_checkout_default_date_sets_14_days_from_today(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Pragmatic Programmer", author="David Thomas", isbn="978-0135957059")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="copy-1", book=book))

        loan = service.checkout("978-0135957059", "Maya")

        assert loan.due_date == date.today() + timedelta(days=14)

    def test_checkout_exhausting_last_copy_raises_no_copy_available(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="copy-1", book=book))
        copy_repo.add(Copy(copy_id="copy-2", book=book))

        first_loan = service.checkout("978-0132350884", "Alice")
        second_loan = service.checkout("978-0132350884", "Bob")

        assert first_loan.copy.copy_id != second_loan.copy.copy_id
        with pytest.raises(NoCopyAvailableError):
            service.checkout("978-0132350884", "Charlie")

    def test_checkout_unknown_isbn_raises_book_not_found(self) -> None:
        _, _, _, service = make_service()

        with pytest.raises(BookNotFoundError):
            service.checkout("000-0000000000", "Alice")

    @pytest.mark.parametrize(
        ("isbn", "borrower"),
        [
            ("", "Alice"),
            ("   ", "Alice"),
            ("978-0132350884", ""),
            ("978-0132350884", "   "),
        ],
    )
    def test_checkout_blank_inputs_raise_value_error(self, isbn: str, borrower: str) -> None:
        _, _, _, service = make_service()

        with pytest.raises(ValueError):
            service.checkout(isbn, borrower)


class TestLibraryServiceReturn:
    """Tests for LibraryService.return_copy."""

    def test_return_copy_success_restores_availability_for_recheckout(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="copy-1", book=book))

        loan = service.checkout("978-0132350884", "Alice")
        returned_loan = service.return_copy(loan.loan_id)

        assert returned_loan.returned is True
        assert returned_loan.copy.is_available is True

        next_loan = service.checkout("978-0132350884", "Bob")
        assert next_loan.copy.copy_id == "copy-1"
        assert next_loan.copy.is_available is False

    def test_return_copy_unknown_loan_raises_loan_not_found(self) -> None:
        _, _, _, service = make_service()

        with pytest.raises(LoanNotFoundError):
            service.return_copy("nonexistent-loan")

    def test_return_copy_twice_raises_loan_already_returned(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Refactoring", author="Martin Fowler", isbn="978-0134757599")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="copy-1", book=book))

        loan = service.checkout("978-0134757599", "Alice")
        service.return_copy(loan.loan_id)

        with pytest.raises(LoanAlreadyReturnedError):
            service.return_copy(loan.loan_id)


class TestLibraryServiceOverdue:
    """Tests for LibraryService.list_overdue (stretch goal)."""

    def test_list_overdue_filters_by_due_date_and_returned_status(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Python Tricks", author="Dan Bader", isbn="978-1775093305")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="c1", book=book))
        copy_repo.add(Copy(copy_id="c2", book=book))
        copy_repo.add(Copy(copy_id="c3", book=book))
        copy_repo.add(Copy(copy_id="c4", book=book))

        # Issued Nov 1 -> due Nov 15 (overdue on Nov 20)
        overdue_loan = service.checkout("978-1775093305", "Alice", checkout_date=date(2026, 11, 1))
        # Issued Nov 1 -> due Nov 15, but already returned (not overdue)
        returned_loan = service.checkout("978-1775093305", "Bob", checkout_date=date(2026, 11, 1))
        service.return_copy(returned_loan.loan_id)
        # Issued Nov 6 -> due Nov 20 (due today, not yet past due date)
        due_today_loan = service.checkout(
            "978-1775093305", "Charlie", checkout_date=date(2026, 11, 6)
        )
        # Issued Nov 10 -> due Nov 24 (future due date)
        future_loan = service.checkout("978-1775093305", "Diana", checkout_date=date(2026, 11, 10))

        fake_today = date(2026, 11, 20)
        overdue = service.list_overdue(today=fake_today)

        assert overdue == [overdue_loan]
        assert due_today_loan not in overdue
        assert future_loan not in overdue

    def test_list_overdue_returns_empty_when_none_past_due(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Fluent Python", author="Luciano Ramalho", isbn="978-1492056355")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="c1", book=book))
        service.checkout("978-1492056355", "Alice", checkout_date=date(2026, 12, 1))

        assert service.list_overdue(today=date(2026, 12, 10)) == []


class TestServiceConfigurationAndAbstraction:
    """Tests for configuration validation and storage-layer decoupling."""

    def test_invalid_loan_days_raises_value_error(self) -> None:
        book_repo = BookRepository()
        copy_repo = CopyRepository()
        loan_repo = LoanRepository()

        with pytest.raises(ValueError):
            LibraryService(book_repo, copy_repo, loan_repo, loan_days=0)

    def test_service_works_with_custom_repository_implementations(self) -> None:
        """Verify LibraryService depends only on protocol methods, not store.py."""

        class CustomBookRepo:
            def __init__(self) -> None:
                self.records: list[Book] = []

            def add(self, book: Book) -> Book:
                self.records.append(book)
                return book

            def get(self, isbn: str) -> Book | None:
                return next((b for b in self.records if b.isbn == isbn), None)

            def list(self) -> list[Book]:
                return list(self.records)

        class CustomCopyRepo:
            def __init__(self) -> None:
                self.records: list[Copy] = []

            def add(self, copy: Copy) -> Copy:
                self.records.append(copy)
                return copy

            def get(self, copy_id: str) -> Copy | None:
                return next((c for c in self.records if c.copy_id == copy_id), None)

            def list_by_isbn(self, isbn: str) -> list[Copy]:
                return [c for c in self.records if c.book.isbn == isbn]

            def list(self) -> list[Copy]:
                return list(self.records)

            def update(self, copy: Copy) -> Copy:
                return copy

        class CustomLoanRepo:
            def __init__(self) -> None:
                self.records: list[Loan] = []

            def add(self, loan: Loan) -> Loan:
                self.records.append(loan)
                return loan

            def get(self, loan_id: str) -> Loan | None:
                return next((entry for entry in self.records if entry.loan_id == loan_id), None)

            def list(self) -> list[Loan]:
                return list(self.records)

            def update(self, loan: Loan) -> Loan:
                return loan

        book_repo = CustomBookRepo()
        copy_repo = CustomCopyRepo()
        loan_repo = CustomLoanRepo()
        book = Book(title="Domain-Driven Design", author="Eric Evans", isbn="978-0321125217")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="c1", book=book))

        service = LibraryService(book_repo, copy_repo, loan_repo)
        loan = service.checkout("978-0321125217", "Nina", checkout_date=date(2026, 12, 1))
        assert loan.copy.is_available is False
        service.return_copy(loan.loan_id)
        assert loan.copy.is_available is True


class TestLibraryServiceSearchAndLookups:
    """Unit tests for search_books, list_books, and get_loan."""

    def test_search_books_ranks_exact_title_above_partial_title_and_author(self) -> None:
        book_repo, _, _, service = make_service()
        author_match = Book(title="Code Craft", author="Python Press", isbn="isbn-1")
        partial_title = Book(title="Fluent Python", author="Luciano Ramalho", isbn="isbn-2")
        title_and_author = Book(title="Python Basics", author="Python Collective", isbn="isbn-3")
        exact_title = Book(title="Python", author="Guido Ross", isbn="isbn-4")
        unrelated = Book(title="Clean Code", author="Robert C. Martin", isbn="isbn-5")

        for book in [author_match, partial_title, title_and_author, exact_title, unrelated]:
            book_repo.add(book)

        results = service.search_books("  pYtHoN ")

        assert results == [exact_title, title_and_author, partial_title, author_match]

    def test_search_books_caps_results_at_top_10(self) -> None:
        book_repo, _, _, service = make_service()
        for idx in range(15):
            book_repo.add(
                Book(title=f"Python Vol {idx}", author="Author", isbn=f"978-{idx:010d}")
            )

        results = service.search_books("python")

        assert len(results) == 10

    def test_search_books_blank_query_returns_empty_and_invalid_limit_raises(self) -> None:
        _, _, _, service = make_service()

        assert service.search_books("   ") == []
        with pytest.raises(ValueError):
            service.search_books("python", limit=0)

    def test_get_loan_and_list_books(self) -> None:
        book_repo, copy_repo, _, service = make_service()
        book = Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884")
        book_repo.add(book)
        copy_repo.add(Copy(copy_id="c1", book=book))

        assert service.list_books() == [book]
        loan = service.checkout("978-0132350884", "Alice")
        assert service.get_loan(loan.loan_id) == loan

        with pytest.raises(LoanNotFoundError):
            service.get_loan("missing-loan")
