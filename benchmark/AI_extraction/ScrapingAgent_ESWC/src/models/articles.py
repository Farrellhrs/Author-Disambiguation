from typing import List

from pydantic import BaseModel, EmailStr


class Author(BaseModel):
    name: str
    affiliations: List[str]
    email: EmailStr


class Article(BaseModel):
    title: str
    authors: List[str]
    url: str
