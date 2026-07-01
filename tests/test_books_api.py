"""
Integration tests for the Book Library API.
Run with: pytest tests/ -v
"""

import pytest
from fastapi.testclient import TestClient

from api.main import app
from api.models.book import book_store

client = TestClient(app)


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def reset_store():
    """Re-seed the store before each test for isolation."""
    book_store.__init__()
    yield


# ─── Health ───────────────────────────────────────────────────────────────────

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


# ─── List Books ───────────────────────────────────────────────────────────────

def test_list_books_returns_paginated_response():
    response = client.get("/api/v1/books/")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "has_more" in data
    assert data["total"] == 10  # seeded with 10 books


def test_list_books_pagination():
    response = client.get("/api/v1/books/?limit=3&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] == 3
    assert data["has_more"] is True
    assert data["next_offset"] == 3


def test_list_books_filter_by_genre():
    response = client.get("/api/v1/books/?genre=Technology")
    assert response.status_code == 200
    data = response.json()
    assert all(b["genre"] == "Technology" for b in data["items"])


def test_list_books_filter_by_availability():
    response = client.get("/api/v1/books/?available=true")
    assert response.status_code == 200
    data = response.json()
    assert all(b["available"] is True for b in data["items"])


# ─── Search ───────────────────────────────────────────────────────────────────

def test_search_books_by_title():
    response = client.get("/api/v1/books/search?q=Clean")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] >= 1
    assert any("Clean" in b["title"] for b in data["items"])


def test_search_books_no_results():
    response = client.get("/api/v1/books/search?q=zzznomatch999")
    assert response.status_code == 200
    assert response.json()["total"] == 0


# ─── Get Book ─────────────────────────────────────────────────────────────────

def test_get_book_success():
    response = client.get("/api/v1/books/1")
    assert response.status_code == 200
    assert response.json()["id"] == 1


def test_get_book_not_found():
    response = client.get("/api/v1/books/9999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


# ─── Create Book ──────────────────────────────────────────────────────────────

def test_create_book_success():
    payload = {
        "title": "Fluent Python",
        "author": "Luciano Ramalho",
        "isbn": "978-1491946008",
        "genre": "Technology",
        "published_year": 2022,
    }
    response = client.post("/api/v1/books/", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Fluent Python"
    assert data["id"] is not None


def test_create_book_duplicate_isbn():
    payload = {
        "title": "Duplicate Book",
        "author": "Some Author",
        "isbn": "978-0132350884",  # same as seeded "Clean Code"
        "genre": "Technology",
        "published_year": 2020,
    }
    response = client.post("/api/v1/books/", json=payload)
    assert response.status_code == 409
    assert "ISBN" in response.json()["detail"]


def test_create_book_invalid_isbn():
    payload = {
        "title": "Bad ISBN Book",
        "author": "Author",
        "isbn": "not-an-isbn",
        "genre": "Technology",
        "published_year": 2020,
    }
    response = client.post("/api/v1/books/", json=payload)
    assert response.status_code == 422


# ─── Update Book ──────────────────────────────────────────────────────────────

def test_update_book_success():
    response = client.patch("/api/v1/books/1", json={"available": False})
    assert response.status_code == 200
    assert response.json()["available"] is False


def test_update_book_not_found():
    response = client.patch("/api/v1/books/9999", json={"available": False})
    assert response.status_code == 404


# ─── Delete Book ──────────────────────────────────────────────────────────────

def test_delete_book_success():
    response = client.delete("/api/v1/books/1")
    assert response.status_code == 204

    # Confirm it's gone
    response = client.get("/api/v1/books/1")
    assert response.status_code == 404


def test_delete_book_not_found():
    response = client.delete("/api/v1/books/9999")
    assert response.status_code == 404
