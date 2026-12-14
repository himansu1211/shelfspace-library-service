"""API-level integration tests for ShelfSpace FastAPI endpoints."""

import pytest
from fastapi.testclient import TestClient

from api import create_app


@pytest.fixture
def client() -> TestClient:
    """Return a TestClient wired to a fresh seeded in-memory ShelfSpace app."""
    return TestClient(create_app())


class TestCheckoutAndLoanEndpoints:
    """Tests for POST /checkout, POST /return/{loan_id}, and GET /loans/{loan_id}."""

    def test_checkout_success_and_get_loan(self, client: TestClient) -> None:
        checkout_resp = client.post(
            "/checkout",
            json={"isbn": "978-1492056355", "borrower_name": "Aarav Sharma"},
        )

        assert checkout_resp.status_code == 201
        loan_data = checkout_resp.json()
        assert loan_data["isbn"] == "978-1492056355"
        assert loan_data["book_title"] == "Fluent Python"
        assert loan_data["borrower_name"] == "Aarav Sharma"
        assert loan_data["returned"] is False
        assert loan_data["loan_id"].startswith("loan-")

        get_resp = client.get(f"/loans/{loan_data['loan_id']}")
        assert get_resp.status_code == 200
        assert get_resp.json() == loan_data

    def test_checkout_no_copies_available_returns_409(self, client: TestClient) -> None:
        # Clean Code (978-0132350884) is seeded with 1 copy
        first = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "Alice"},
        )
        assert first.status_code == 201

        second = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "Bob"},
        )
        assert second.status_code == 409
        assert "No available copies" in second.json()["detail"]

    def test_checkout_unknown_isbn_returns_404(self, client: TestClient) -> None:
        response = client.post(
            "/checkout",
            json={"isbn": "000-0000000000", "borrower_name": "Alice"},
        )

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_checkout_blank_borrower_returns_400(self, client: TestClient) -> None:
        response = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "   "},
        )

        assert response.status_code == 400
        assert "borrower_name" in response.json()["detail"]

    def test_get_unknown_loan_returns_404(self, client: TestClient) -> None:
        response = client.get("/loans/nonexistent-loan-id")

        assert response.status_code == 404
        assert "nonexistent-loan-id" in response.json()["detail"]

    def test_return_copy_success_and_double_return_returns_409(self, client: TestClient) -> None:
        checkout_resp = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "Alice"},
        )
        loan_id = checkout_resp.json()["loan_id"]

        return_resp = client.post(f"/return/{loan_id}")
        assert return_resp.status_code == 200
        assert return_resp.json()["returned"] is True

        # Copy is available again for another checkout
        recheckout_resp = client.post(
            "/checkout",
            json={"isbn": "978-0132350884", "borrower_name": "Bob"},
        )
        assert recheckout_resp.status_code == 201

        # Returning the first loan a second time raises 409 Conflict
        duplicate_return = client.post(f"/return/{loan_id}")
        assert duplicate_return.status_code == 409
        assert "already been returned" in duplicate_return.json()["detail"]

    def test_return_unknown_loan_returns_404(self, client: TestClient) -> None:
        response = client.post("/return/loan-does-not-exist")

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()


class TestBookListingAndSearchEndpoints:
    """Tests for GET /books (with pagination) and GET /books/search."""

    def test_list_books_pagination_boundaries(self, client: TestClient) -> None:
        page1 = client.get("/books?page=1&page_size=10")
        page2 = client.get("/books?page=2&page_size=10")
        page3 = client.get("/books?page=3&page_size=10")
        page4 = client.get("/books?page=4&page_size=10")

        assert page1.status_code == 200
        assert page2.status_code == 200
        assert page3.status_code == 200
        assert page4.status_code == 200

        d1, d2, d3, d4 = page1.json(), page2.json(), page3.json(), page4.json()
        assert d1["total"] == 24
        assert d1["total_pages"] == 3
        assert len(d1["items"]) == 10
        assert len(d2["items"]) == 10
        assert len(d3["items"]) == 4
        assert len(d4["items"]) == 0

        isbns_p1 = {item["isbn"] for item in d1["items"]}
        isbns_p2 = {item["isbn"] for item in d2["items"]}
        isbns_p3 = {item["isbn"] for item in d3["items"]}
        assert len(isbns_p1 | isbns_p2 | isbns_p3) == 24

    def test_search_books_ranks_exact_match_before_partial_and_caps_at_10(
        self, client: TestClient
    ) -> None:
        response = client.get("/books/search?q=python")

        assert response.status_code == 200
        results = response.json()
        assert len(results) == 10
        titles = [book["title"] for book in results]
        # Exact title match (+10) first, title+author (+8) second, partial title (+5) next
        assert titles[0] == "Python"
        assert titles[1] == "Dead Simple Python"
        assert "Fluent Python" in titles[2:]
        # Author-only match (+3) does not outrank the +5 title matches into top 10
        assert "Systems Programming Guide" not in titles

    def test_search_books_design_exact_match_before_partial_matches(
        self, client: TestClient
    ) -> None:
        response = client.get("/books/search?q=design")

        assert response.status_code == 200
        titles = [book["title"] for book in response.json()]
        assert titles[0] == "Design"
        assert "Designing Data-Intensive Applications" in titles[1:]
        assert "Domain-Driven Design" in titles[1:]
        assert "Design Patterns" in titles[1:]

    def test_search_books_matches_author_and_handles_no_matches(self, client: TestClient) -> None:
        martin_resp = client.get("/books/search?q=martin")
        assert martin_resp.status_code == 200
        martin_titles = [book["title"] for book in martin_resp.json()]
        assert "Clean Code" in martin_titles
        assert "Designing Data-Intensive Applications" in martin_titles

        empty_resp = client.get("/books/search?q=nonexistent-keyword-xyz")
        assert empty_resp.status_code == 200
        assert empty_resp.json() == []
