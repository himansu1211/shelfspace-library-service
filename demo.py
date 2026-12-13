"""Interactive CLI demonstration of the ShelfSpace library lending service."""

from datetime import date

from library_service import (
    LibraryService,
    LoanAlreadyReturnedError,
    NoCopyAvailableError,
)
from models import Book, Copy
from store import BookRepository, CopyRepository, LoanRepository


def main() -> None:
    """Run an end-to-end lending workflow using the in-memory store."""
    book_repo = BookRepository()
    copy_repo = CopyRepository()
    loan_repo = LoanRepository()
    service = LibraryService(book_repo=book_repo, copy_repo=copy_repo, loan_repo=loan_repo)

    ddia = Book(
        title="Designing Data-Intensive Applications",
        author="Martin Kleppmann",
        isbn="978-1449373320",
    )
    clean_code = Book(
        title="Clean Code",
        author="Robert C. Martin",
        isbn="978-0132350884",
    )
    book_repo.add(ddia)
    book_repo.add(clean_code)

    copy_repo.add(Copy(copy_id="DDIA-01", book=ddia))
    copy_repo.add(Copy(copy_id="CC-01", book=clean_code))

    print("=== ShelfSpace: Library Lending Service Demo ===")
    print(f"Catalog books loaded: {len(book_repo.list())}")

    loan_1 = service.checkout("978-1449373320", "Aarav", checkout_date=date(2026, 11, 1))
    print(
        f"[CHECKOUT] {loan_1.borrower_name} borrowed '{loan_1.copy.book.title}' "
        f"(copy={loan_1.copy.copy_id}, loan_id={loan_1.loan_id}, due={loan_1.due_date})"
    )

    try:
        service.checkout("978-1449373320", "Maya", checkout_date=date(2026, 11, 5))
    except NoCopyAvailableError as exc:
        print(f"[BLOCKED]  {exc}")

    overdue_loans = service.list_overdue(today=date(2026, 11, 20))
    print(f"[OVERDUE]  As of 2026-11-20: {len(overdue_loans)} overdue loan(s)")
    for overdue in overdue_loans:
        print(f"           - {overdue.loan_id}: {overdue.borrower_name} (due {overdue.due_date})")

    returned = service.return_copy(loan_1.loan_id)
    print(
        f"[RETURN]   Loan {returned.loan_id} returned; "
        f"copy {returned.copy.copy_id} available={returned.copy.is_available}"
    )

    try:
        service.return_copy(loan_1.loan_id)
    except LoanAlreadyReturnedError as exc:
        print(f"[GUARD]    {exc}")

    loan_2 = service.checkout("978-1449373320", "Maya", checkout_date=date(2026, 11, 21))
    print(
        f"[RE-LEND]  {loan_2.borrower_name} borrowed copy={loan_2.copy.copy_id} "
        f"(due={loan_2.due_date})"
    )


if __name__ == "__main__":
    main()
