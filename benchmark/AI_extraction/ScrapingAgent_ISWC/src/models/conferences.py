from datetime import date
from typing import Annotated, List, Literal

from pydantic import BaseModel, Field

from .articles import Article


class ConferenceProceedingInitial(BaseModel):
    title: str = Field(..., description="The title of the conference")
    url: str = Field(..., description="The url of the conference")


# class ConferenceProceeding(BaseModel):
#     title: str = Field(..., description="The title of the conference")
#     location: str = Field(..., description="The location of the conference")
#     start_date: str = Field(..., description="The start date of the conference")
#     end_date: str = Field(..., description="The end date of the conference")
#     topics: str = Field(..., description="The topics of the conference")
#     url: str = Field(..., description="The url of the conference")
#     year: int = Field(..., description="The year of the conference")
#     publisher: str = Field(..., description="The publisher of the conference")
#     submission_date: str = Field(..., description="The date of the submission")


class ConferenceCommittee(BaseModel):
    """A member of a conference committee."""

    name: str
    role: str


class ConferenceImportantDate(BaseModel):
    """An important milestone in the conference timeline."""

    name: str
    date: Annotated[date, Field(description="Deadline or key event date")]


class ConferencePaper(BaseModel):
    """Structured metadata for a conference paper."""

    name: str
    abstract: str
    authors: List[str]


class ConferenceProceeding(BaseModel):
    """Structured metadata for a conference proceeding."""

    title: str
    location: str
    start_date: str
    end_date: str
    topics: List[str]
    url: str
    year: int
    publisher: str
    important_dates: List[ConferenceImportantDate]
    committees: List[ConferenceCommittee]
    accepted_papers: List[Article]


class ConferenceClassification(BaseModel):
    """Schema for classifying conference pages."""

    label: Literal[
        "conference_list", "single_conference", "not_a_conference_page"
    ]
    reason: str


class ConferenceMetadata(BaseModel):
    """Schema for structured conference metadata."""

    title: str
    location: str
    start_date: str
    end_date: str
    topics: List[str]
    url: str
    year: int
    publisher: Annotated[
        str, Field(description="The publisher of the conference")
    ]
