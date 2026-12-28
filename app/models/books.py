from datetime import date

from pydantic import BaseModel, Field, field_validator


class BookInput(BaseModel):
    title: str = Field(..., min_length=3, max_length=100, description="Title of the book")
    author: str = Field(..., min_length=3, max_length=100, description="Author of the book")
    isbn: str | None = Field(None, description="ISBN of the book")
    published_date: date | None = Field(None, description="Published date of the book")

    @field_validator('published_date')
    def validate_published_date(cls, v):
        if v and v > date.today():
            raise ValueError('Published date cannot be in the future')
        return v

class Book(BookInput):
    id: int = Field(..., description="ID of the book")
