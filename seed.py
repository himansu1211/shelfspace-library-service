"""Seed data helper populating the in-memory catalog with varied books and copies."""

from models import Book, Copy
from store import BookRepository, CopyRepository

# Catalog entries: (Book, number_of_copies)
SEED_BOOKS: list[tuple[Book, int]] = [
    (Book(title="Fluent Python", author="Luciano Ramalho", isbn="978-1492056355"), 2),
    (Book(title="Python Tricks", author="Dan Bader", isbn="978-1775093305"), 2),
    (Book(title="Effective Python", author="Brett Slatkin", isbn="978-0134853987"), 2),
    (Book(title="Python Crash Course", author="Eric Matthes", isbn="978-1718502703"), 2),
    (Book(title="Learning Python", author="Mark Lutz", isbn="978-1449355739"), 2),
    (Book(title="Python", author="Guido Ross", isbn="978-0000000001"), 2),
    (Book(title="High Performance Python", author="Micha Gorelick", isbn="978-1492055020"), 2),
    (
        Book(
            title="Architecture Patterns with Python",
            author="Harry Percival",
            isbn="978-1492052203",
        ),
        2,
    ),
    (Book(title="Python Testing with pytest", author="Brian Okken", isbn="978-1680508604"), 2),
    (
        Book(
            title="Automate the Boring Stuff with Python",
            author="Al Sweigart",
            isbn="978-1593279929",
        ),
        2,
    ),
    (Book(title="Serious Python", author="Julien Danjou", isbn="978-1593278786"), 2),
    (Book(title="Dead Simple Python", author="Python Press Collective", isbn="978-1718500921"), 2),
    (Book(title="Systems Programming Guide", author="Python Guild", isbn="978-0000000002"), 2),
    (Book(title="Clean Code", author="Robert C. Martin", isbn="978-0132350884"), 1),
    (Book(title="Clean Architecture", author="Robert C. Martin", isbn="978-0134494166"), 2),
    (Book(title="The Clean Coder", author="Robert C. Martin", isbn="978-0137081073"), 2),
    (Book(title="Clean Agile", author="Robert C. Martin", isbn="978-0135781869"), 2),
    (Book(title="Design", author="Don Norman", isbn="978-0465050659"), 2),
    (
        Book(
            title="Designing Data-Intensive Applications",
            author="Martin Kleppmann",
            isbn="978-1449373320",
        ),
        2,
    ),
    (Book(title="Domain-Driven Design", author="Eric Evans", isbn="978-0321125217"), 2),
    (Book(title="Design Patterns", author="Erich Gamma", isbn="978-0201633610"), 2),
    (Book(title="System Design Interview", author="Alex Xu", isbn="978-1736049112"), 2),
    (Book(title="Database Internals", author="Alex Petrov", isbn="978-1492040347"), 2),
    (Book(title="Grokking Algorithms", author="Aditya Bhargava", isbn="978-1617292231"), 2),
]


def seed_catalog(book_repo: BookRepository, copy_repo: CopyRepository) -> None:
    """Populate repositories with the default ShelfSpace catalog."""
    for book, copy_count in SEED_BOOKS:
        book_repo.add(book)
        for index in range(1, copy_count + 1):
            copy_repo.add(Copy(copy_id=f"{book.isbn}-{index}", book=book, is_available=True))
