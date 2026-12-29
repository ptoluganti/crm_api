from typing import Annotated

import psycopg
from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from psycopg.rows import dict_row

from app.auth import AUTH_RESPONSES, bearer_scheme
from app.database import get_db
from app.models.books import Book, BookInput
from app.models.responses import ApiResponse, api_response

router = APIRouter(
    prefix="/books",
    tags=["Books"],
    dependencies=[Depends(bearer_scheme)],
    responses=AUTH_RESPONSES,
)

Database = Annotated[psycopg.Connection, Depends(get_db, scope="function")]
BookId = Annotated[int, Path(ge=1, le=9223372036854775807)]


@router.get("", response_model=ApiResponse[list[Book]])
def list_books(
    db: Database,
    request: Request,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> ApiResponse:
    offset = (page - 1) * page_size
    with db.cursor(row_factory=dict_row) as cursor:
        rows = cursor.execute(
            """
            SELECT id, title, author, isbn, published_date
            FROM books
            ORDER BY id
            LIMIT %s OFFSET %s
            """,
            (page_size, offset),
        ).fetchall()
    return api_response(request, [Book.model_validate(row) for row in rows])


@router.post("", response_model=ApiResponse[Book], status_code=status.HTTP_201_CREATED)
def create_book(book: BookInput, db: Database, request: Request) -> ApiResponse:
    with db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            INSERT INTO books (title, author, isbn, published_date)
            VALUES (%s, %s, %s, %s)
            RETURNING id, title, author, isbn, published_date
            """,
            (book.title, book.author, book.isbn, book.published_date),
        ).fetchone()
    return api_response(request, Book.model_validate(row))


@router.get("/{book_id}", response_model=ApiResponse[Book])
def get_book(book_id: BookId, db: Database, request: Request) -> ApiResponse:
    with db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            "SELECT id, title, author, isbn, published_date FROM books WHERE id = %s",
            (book_id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return api_response(request, Book.model_validate(row))


@router.put("/{book_id}", response_model=ApiResponse[Book])
def update_book(book_id: BookId, book: BookInput, db: Database, request: Request) -> ApiResponse:
    with db.cursor(row_factory=dict_row) as cursor:
        row = cursor.execute(
            """
            UPDATE books SET title = %s, author = %s, isbn = %s, published_date = %s
            WHERE id = %s
            RETURNING id, title, author, isbn, published_date
            """,
            (book.title, book.author, book.isbn, book.published_date, book_id),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return api_response(request, Book.model_validate(row))


# Returns 200 with an envelope rather than 204, because a 204 response cannot
# carry the correlation/invocation body.
@router.delete("/{book_id}", response_model=ApiResponse[None])
def delete_book(book_id: BookId, db: Database, request: Request) -> ApiResponse:
    with db.cursor() as cursor:
        row = cursor.execute(
            "DELETE FROM books WHERE id = %s RETURNING id", (book_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return api_response(request)
