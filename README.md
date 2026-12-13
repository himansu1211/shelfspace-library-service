# ShelfSpace: Library Lending Service

A clean, layered Python implementation of a library lending service built with domain dataclasses, dictionary-backed in-memory repositories, and a decoupled service layer before introducing a database or web API.

## Architecture & Module Layout

```text
.
├── models.py                 # Domain dataclasses: Book, Copy, Loan
├── store.py                  # In-memory dict-backed repositories (Book, Copy, Loan)
├── library_service.py        # Business rules, repository Protocols, and domain exceptions
├── demo.py                   # End-to-end CLI workflow demonstration
├── tests/
│   └── test_library_service.py  # Pytest unit tests for repos, checkout, return, and overdue
├── pyproject.toml            # Pytest, Ruff, and Mypy configuration
└── requirements.txt          # Development dependencies
```

### Layer Responsibilities

1. **Domain Layer (`models.py`)**: Defines `Book`, `Copy`, and `Loan` using Python `@dataclass`.
2. **Storage Layer (`store.py`)**: Implements `BookRepository`, `CopyRepository`, and `LoanRepository` backed by plain Python `dict`s keyed by ID (`isbn`, `copy_id`, `loan_id`). Contains zero business rules.
3. **Service Layer (`library_service.py`)**: Defines structural repository `Protocol` interfaces (`BookRepositoryProtocol`, `CopyRepositoryProtocol`, `LoanRepositoryProtocol`) and implements `LibraryService`:
   - `checkout(isbn, borrower_name, checkout_date=None)` — finds an available copy, marks it unavailable, and creates a 14-day `Loan` (raising `BookNotFoundError` or `NoCopyAvailableError`).
   - `return_copy(loan_id)` — marks the loan returned and restores copy availability (raising `LoanNotFoundError` or `LoanAlreadyReturnedError`).
   - `list_overdue(today=None)` — returns all unreturned loans whose `due_date` is strictly before `today`.

Because `library_service.py` depends only on `Protocol` interfaces rather than concrete classes in `store.py`, the in-memory store can later be swapped for a database without modifying business logic.

## Getting Started

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Run the unit tests

```bash
pytest -v
```

### 3. Run the demo script

```bash
python demo.py
```
