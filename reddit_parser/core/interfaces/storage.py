"""Storage Service Interface.

Defines the contract for persisting parsed and validated Reddit items.
"""

from abc import ABC, abstractmethod
from typing import List
from reddit_parser.models.data_models import RedditPost


class IStorageService(ABC):
    """Abstract interface defining required actions for the persistence layer."""

    @abstractmethod
    async def save_posts(self, posts: List[RedditPost], filename_prefix: str) -> str:
        """Persist verified post items to downstream storage systems safely.

        Args:
            posts (List[RedditPost]): List of validated posts to write.
            filename_prefix (str): Prefix or tag to categorize the saved batch file.

        Returns:
            str: Destination URI or filepath where data is stored.

        Raises:
            StorageError: If storage system is inaccessible or writing fails.
        """
        pass
