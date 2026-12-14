"""FastAPI REST API exposing the ShelfSpace LibraryService."""

from datetime import date
from math import ceil

from fastapi import FastAPI, Query, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from library_service import (
    BookNotFoundError,
    LibraryService,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    NoCopyAvailableError,
)
from models import Book, Loan
from seed import seed_catalog
from store import BookRepository, CopyRepository, LoanRepository

EXCEPTION_STATUS_MAP: tuple[tuple[type[Exception], int], ...] = (
    (BookNotFoundError, status.HTTP_404_NOT_FOUND),
    (LoanNotFoundError, status.HTTP_404_NOT_FOUND),
    (NoCopyAvailableError, status.HTTP_409_CONFLICT),
    (LoanAlreadyReturnedError, status.HTTP_409_CONFLICT),
    (ValueError, status.HTTP_400_BAD_REQUEST),
)


class CheckoutRequest(BaseModel):
    """Request body for checking out a book copy."""

    isbn: str
    borrower_name: str


class BookResponse(BaseModel):
    """Serialized representation of a book in the catalog."""

    title: str
    author: str
    isbn: str

    @classmethod
    def from_domain(cls, book: Book) -> "BookResponse":
        """Build a response model from a domain Book dataclass."""
        return cls(title=book.title, author=book.author, isbn=book.isbn)


class PaginatedBooksResponse(BaseModel):
    """Paginated listing of books in the library catalog."""

    items: list[BookResponse]
    page: int
    page_size: int
    total: int
    total_pages: int


class LoanResponse(BaseModel):
    """Serialized representation of a lending transaction."""

    loan_id: str
    isbn: str
    book_title: str
    copy_id: str
    borrower_name: str
    due_date: date
    returned: bool

    @classmethod
    def from_domain(cls, loan: Loan) -> "LoanResponse":
        """Build a response model from a domain Loan dataclass."""
        return cls(
            loan_id=loan.loan_id,
            isbn=loan.copy.book.isbn,
            book_title=loan.copy.book.title,
            copy_id=loan.copy.copy_id,
            borrower_name=loan.borrower_name,
            due_date=loan.due_date,
            returned=loan.returned,
        )


def _register_exception_handlers(app: FastAPI) -> None:
    """Map domain exceptions to HTTP status codes in the API layer."""

    async def handle_domain_exception(_request: Request, exc: Exception) -> JSONResponse:
        status_code = next(
            (code for exc_type, code in EXCEPTION_STATUS_MAP if isinstance(exc, exc_type)),
            status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
        return JSONResponse(status_code=status_code, content={"detail": str(exc)})

    for exc_type, _ in EXCEPTION_STATUS_MAP:
        app.add_exception_handler(exc_type, handle_domain_exception)


def create_app(service: LibraryService | None = None, *, seed: bool = True) -> FastAPI:
    """Application factory creating a configured FastAPI instance."""
    if service is None:
        book_repo = BookRepository()
        copy_repo = CopyRepository()
        loan_repo = LoanRepository()
        if seed:
            seed_catalog(book_repo, copy_repo)
        active_service = LibraryService(
            book_repo=book_repo,
            copy_repo=copy_repo,
            loan_repo=loan_repo,
        )
    else:
        active_service = service

    app = FastAPI(
        title="ShelfSpace: Library Lending Service",
        version="0.2.0",
        description="Layered REST API for library book catalog search, checkout, and returns.",
    )
    _register_exception_handlers(app)

    @app.post(
        "/checkout",
        response_model=LoanResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def checkout_book(payload: CheckoutRequest) -> LoanResponse:
        """Check out an available copy of a book by ISBN."""
        loan = active_service.checkout(isbn=payload.isbn, borrower_name=payload.borrower_name)
        return LoanResponse.from_domain(loan)

    @app.post("/return/{loan_id}", response_model=LoanResponse)
    def return_book(loan_id: str) -> LoanResponse:
        """Return a borrowed book copy by loan ID."""
        loan = active_service.return_copy(loan_id)
        return LoanResponse.from_domain(loan)

    @app.get("/books", response_model=PaginatedBooksResponse)
    def list_books(
        page: int = Query(1, ge=1, description="1-based page number"),
        page_size: int = Query(10, ge=1, le=100, description="Number of books per page"),
    ) -> PaginatedBooksResponse:
        """List catalog books with pagination."""
        books = active_service.list_books()
        total = len(books)
        total_pages = ceil(total / page_size) if total > 0 else 0
        start = (page - 1) * page_size
        page_items = books[start : start + page_size]
        return PaginatedBooksResponse(
            items=[BookResponse.from_domain(book) for book in page_items],
            page=page,
            page_size=page_size,
            total=total,
            total_pages=total_pages,
        )

    @app.get("/books/search", response_model=list[BookResponse])
    def search_books(
        q: str = Query(..., min_length=1, description="Search query matched against title/author"),
    ) -> list[BookResponse]:
        """Search books ranked by title/author relevance (top 10 results)."""
        matches = active_service.search_books(q)
        return [BookResponse.from_domain(book) for book in matches]

    @app.get("/loans/{loan_id}", response_model=LoanResponse)
    def get_loan(loan_id: str) -> LoanResponse:
        """Retrieve loan details by loan ID."""
        loan = active_service.get_loan(loan_id)
        return LoanResponse.from_domain(loan)

    return app


app = create_app()
