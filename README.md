# ShelfSpace: Library Lending Service

A layered Python library lending service built with domain dataclasses, dictionary-backed in-memory repositories, a decoupled `LibraryService` layer, relevance-ranked book search, and a FastAPI REST API.

## Architecture & Module Layout

```text
.
├── models.py                    # Domain dataclasses: Book, Copy, Loan
├── store.py                     # In-memory dict-backed repositories (Book, Copy, Loan)
├── library_service.py           # Business rules, Protocols, search ranking, domain exceptions
├── seed.py                      # Catalog seed helper (24 books with physical copies)
├── api.py                       # FastAPI REST endpoints and exception-to-HTTP mapping
├── demo.py                      # End-to-end CLI workflow demonstration
├── tests/
│   ├── test_library_service.py  # Unit tests for repositories and LibraryService
│   └── test_api.py              # API integration tests using FastAPI TestClient
├── pyproject.toml               # Pytest, Ruff, and Mypy configuration
└── requirements.txt             # Runtime and test dependencies
```

### Layer Responsibilities

1. **Domain Layer (`models.py`)**: Defines `Book`, `Copy`, and `Loan` dataclasses.
2. **Storage Layer (`store.py`)**: Implements `BookRepository`, `CopyRepository`, and `LoanRepository` backed by plain Python `dict`s keyed by ID (`isbn`, `copy_id`, `loan_id`). Contains zero business rules.
3. **Service Layer (`library_service.py`)**: Defines structural repository `Protocol` interfaces and implements `LibraryService`:
   - `checkout(isbn, borrower_name, checkout_date=None)` — finds an available copy, marks it unavailable, and creates a 14-day `Loan`.
   - `return_copy(loan_id)` — marks the loan returned and restores copy availability.
   - `get_loan(loan_id)` — retrieves a loan by ID or raises `LoanNotFoundError`.
   - `list_books()` — lists all catalog books.
   - `search_books(query, limit=10)` — scores books (`+10` exact title, `+5` title contains query, `+3` author contains query, case-insensitive), sorts descending with `sorted(..., key=..., reverse=True)`, and returns the top 10 matches.
   - `list_overdue(today=None)` — returns unreturned loans past their due date.
4. **API Layer (`api.py`)**: Exposes `LibraryService` over HTTP with FastAPI and maps domain exceptions to HTTP status codes (`BookNotFoundError`/`LoanNotFoundError` → `404`, `NoCopyAvailableError`/`LoanAlreadyReturnedError` → `409`, `ValueError` → `400`).

## REST API Endpoints

| Method & Path | Description | Status Codes |
| --- | --- | --- |
| `GET /books?page=1&page_size=10` | List catalog books with pagination | `200`, `422` |
| `GET /books/search?q=<query>` | Relevance-ranked book search (top 10) | `200`, `422` |
| `POST /checkout` | Borrow an available copy (`isbn`, `borrower_name`) | `201`, `400`, `404`, `409` |
| `POST /return/{loan_id}` | Return a borrowed copy | `200`, `404`, `409` |
| `GET /loans/{loan_id}` | Retrieve loan details by ID | `200`, `404` |

## Getting Started

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the unit and API test suites

```bash
pytest -v
```

To run Week 1 unit tests and Week 2 API tests separately:

```bash
pytest tests/test_library_service.py -v
pytest tests/test_api.py -v
```

### 3. Run the FastAPI server locally

```bash
uvicorn api:app --reload
```

Interactive Swagger docs are then available at `http://127.0.0.1:8000/docs`.

### Example API Requests

```bash
# List page 1 of seeded books
curl "http://127.0.0.1:8000/books?page=1&page_size=10"

# Search books by relevance (exact title matches rank first)
curl "http://127.0.0.1:8000/books/search?q=python"

# Check out a copy
curl -X POST "http://127.0.0.1:8000/checkout" \
  -H "Content-Type: application/json" \
  -d '{"isbn": "978-0132350884", "borrower_name": "Aarav Sharma"}'

# Look up a loan
curl "http://127.0.0.1:8000/loans/<loan_id>"

# Return a loan
curl -X POST "http://127.0.0.1:8000/return/<loan_id>"
```
