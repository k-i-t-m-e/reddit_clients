"""DOM Parser Interface.

Defines the contract for parsing raw HTML documents into structured Pydantic objects.
"""

from abc import ABC, abstractmethod
from typing import List
from reddit_parser.models.data_models import RedditPost


class IDOMParser(ABC):
    """Abstract interface defining operations for DOM text and structural extraction."""

    @abstractmethod
    def parse_posts(self, html_content: str, subreddit_name: str) -> List[RedditPost]:
        """Extract post cards from the HTML body, parse fields, and return validated posts.

        Args:
            html_content (str): Raw HTML content fetched from target page.
            subreddit_name (str): Target subreddit category identifier.

        Returns:
            List[RedditPost]: List of fully validated Pydantic RedditPost instances.

        Raises:
            LayoutChangedError: If layout has shifted significantly and markers cannot be located.
            DataValidationError: If element content fails validations (e.g. empty details).
        """
        pass
