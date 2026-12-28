from datetime import date

from pydantic import BaseModel


class BookInput(BaseModel):
    title: str
    author: str
    isbn: str | None = None
    published_date: date | None = None


class Book(BookInput):
    id: int
