from datetime import date

from pydantic import BaseModel


class BookInput(BaseModel):
    title: str
    author: str
    isbn: str | None = None
    published_date: date | None = None

    # Add validation title and author are not empty
    @classmethod
    def __get_validators__(cls):
        yield cls.validate_title_author

    @classmethod
    def validate_title_author(cls, values):
        title = values.get('title')
        author = values.get('author')
        if not title or not title.strip():
            raise ValueError('Title must not be empty')
        if not author or not author.strip():
            raise ValueError('Author must not be empty')
        return values

class Book(BookInput):
    id: int
