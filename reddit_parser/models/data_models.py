"""Reddit Data Validation Models.

Strict validation using Pydantic to ensure all scraped fields are well-formed
and reject empty structures to protect downstream storage systems.
"""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field, HttpUrl, field_validator


class RedditPost(BaseModel):
    """Pydantic model representing a structured, fully-validated Reddit Post."""
    post_id: str = Field(..., min_length=3, description="Unique ID of the Reddit post")
    title: str = Field(..., min_length=1, description="Post title text. Cannot be empty.")
    author: str = Field(..., min_length=1, description="Author username. Cannot be empty.")
    score: int = Field(0, description="Post upvote count")
    url: str = Field(..., description="Canonical URL to the Reddit post or outbound link")
    created_utc: datetime = Field(..., description="Timestamp of post creation in UTC")
    subreddit: str = Field(..., min_length=1, description="Subreddit name (e.g. 'r/Python')")
    content: str = Field("", description="Body text content of the post")

    @field_validator("title", "author", "subreddit")
    @classmethod
    def strip_and_validate_strings(cls, v: str) -> str:
        """Ensure string fields are not purely whitespace."""
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or blank space")
        return cleaned

    @field_validator("url")
    @classmethod
    def validate_url(cls, v: str) -> str:
        """Validate URL shape and check it is not empty."""
        if not v.startswith("http://") and not v.startswith("https://") and not v.startswith("/"):
            raise ValueError(f"Invalid URL structure: {v}")
        return v


class ParserExecutionResult(BaseModel):
    """Wrapper model representing a successful execution result with schema validation counts."""
    subreddit: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    total_found: int = Field(default=0, ge=0)
    parsed_successfully: int = Field(default=0, ge=0)
    posts: List[RedditPost] = Field(default_factory=list)

    @field_validator("posts")
    @classmethod
    def ensure_non_empty_results(cls, v: List[RedditPost]) -> List[RedditPost]:
        """Validate that parsed posts list is not empty during a supposedly successful scrape execution."""
        if not v:
            raise ValueError("No valid posts were parsed. Scraping pipeline returned empty list.")
        return v
