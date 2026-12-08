"""Local Storage Infrastructure.

Writes validated model outputs onto local directories as JSON files,
safeguarding system files from corrupted or empty saves.
"""

import os
import json
import logging
from typing import List
from datetime import datetime

from reddit_parser.core.interfaces.storage import IStorageService
from reddit_parser.config.settings import ParserSettings
from reddit_parser.models.data_models import RedditPost
from reddit_parser.exceptions.custom_exceptions import StorageError

logger = logging.getLogger("LocalStorageService")


class LocalStorageService(IStorageService):
    """File-system JSON storage layer."""

    def __init__(self, settings: ParserSettings):
        """Initialize settings configuration.

        Args:
            settings (ParserSettings): Global system configurations.
        """
        self._settings = settings.storage

    async def save_posts(self, posts: List[RedditPost], filename_prefix: str) -> str:
        """Persist structured records into JSON output folders.

        Args:
            posts (List[RedditPost]): List of validated posts.
            filename_prefix (str): Prefix tag (e.g., 'subreddit_python').

        Returns:
            str: Path to saved file.

        Raises:
            StorageError: If directories cannot be created or file write fails.
        """
        # Hard check: Absolutely never allow empty structures to write
        if not posts:
            raise StorageError("Refusing to save: target dataset list is empty.")

        output_dir = os.path.abspath(self._settings.output_directory)
        os.makedirs(output_dir, exist_ok=True)

        timestamp_str = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp_str}.{self._settings.file_format}"
        file_path = os.path.join(output_dir, filename)

        try:
            # Serialize models safely
            serialized_data = [post.model_dump(mode="json") for post in posts]
            
            # Additional integrity validation before writing
            if not serialized_data or len(serialized_data) == 0:
                raise StorageError("Serialization yielded empty payload structure.")

            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(serialized_data, f, indent=4, ensure_ascii=False)

            logger.info("Saved %d post models to target file: %s", len(posts), file_path)
            return file_path

        except IOError as io_err:
            logger.error("IO Failure writing data to local path %s: %s", file_path, io_err)
            raise StorageError(f"Failed writing results to disk: {io_err}") from io_err
        except Exception as e:
            logger.error("Unexpected parsing/write failure during storage save: %s", e)
            raise StorageError(f"Storage operation failed due to unknown exception: {e}") from e
