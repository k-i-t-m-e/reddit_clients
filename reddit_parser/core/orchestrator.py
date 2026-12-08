"""Reddit Parser Orchestration Engine.

Acts as the principal entry point that orchestrates the execution flow between 
network, parser, and storage services. Implements Dependency Inversion and SOLID design.
"""

import logging
from typing import List, Optional

from reddit_parser.config.settings import ParserSettings
from reddit_parser.core.interfaces.browser import IBrowserService
from reddit_parser.core.interfaces.parser import IDOMParser
from reddit_parser.core.interfaces.storage import IStorageService
from reddit_parser.models.data_models import RedditPost, ParserExecutionResult
from reddit_parser.exceptions.custom_exceptions import (
    RedditParserException,
    BrowserServiceError,
    DOMParserError,
    DataValidationError,
    StorageError
)

# Setup logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("RedditParserOrchestrator")


class RedditParserOrchestrator:
    """Orchestrator class coordinating browser actions, DOM parsing, and data persistence.

    Uses Dependency Injection to accept service implementations conforming to abstract interfaces.
    """

    def __init__(
        self,
        settings: ParserSettings,
        browser_service: IBrowserService,
        dom_parser: IDOMParser,
        storage_service: IStorageService
    ):
        """Initialize the Orchestrator with configuration and infrastructure dependencies.

        Args:
            settings (ParserSettings): Global system configurations.
            browser_service (IBrowserService): Network browser driver.
            dom_parser (IDOMParser): DOM analyzer engine.
            storage_service (IStorageService): Data storage backend.
        """
        self._settings = settings
        self._browser = browser_service
        self._parser = dom_parser
        self._storage = storage_service

    async def run_subreddit_parsing(self, subreddit: str) -> ParserExecutionResult:
        """Execute a full parsing workflow for a target subreddit.

        Loads page, fetches dynamic DOM, parses elements, performs strict validation,
        and persists output only if it contains verified records.

        Args:
            subreddit (str): Target subreddit name (e.g., 'Python').

        Returns:
            ParserExecutionResult: Validated execution log with stored posts.

        Raises:
            RedditParserException: The root wrapper exception containing failure reasons.
        """
        url = f"https://www.reddit.com/r/{subreddit.replace('r/', '')}/new/"
        logger.info("Starting parsing pipeline for subreddit: %s (URL: %s)", subreddit, url)

        import os
        # Safety Alert: Ensure proxy configuration exists, else raise immediate exception
        proxy_server = os.getenv("PROXY_SERVER") or self._settings.browser.proxy_server
        if not proxy_server:
            raise RedditParserException(
                "Security Alert: Proxy-Cheap configuration not found in .env or settings. "
                "Aborting execution to prevent real IP exposure."
            )

        logger.info("Initializing connection using Proxy-Cheap configuration from .env...")
        max_retries = self._settings.parser.max_retries
        html_content = None

        for attempt in range(max_retries):
            attempt_num = attempt + 1
            logger.info("Connection attempt %d/%d...", attempt_num, max_retries)

            try:
                # 1. Initialize Browser
                await self._browser.initialize()

                # 2. Fetch DOM HTML Content
                logger.info("Fetching webpage DOM contents...")
                html_content = await self._browser.fetch_page_html(url)

                if html_content and len(html_content.strip()) >= 500:
                    logger.info("Successfully fetched working HTML content on attempt %d.", attempt_num)
                    break
                else:
                    raise BrowserServiceError("Returned HTML content is empty or unexpectedly short.")

            except BrowserServiceError as bse:
                logger.warning(
                    "BrowserServiceError on attempt %d/%d: %s. Releasing current browser instance...",
                    attempt_num, max_retries, bse
                )
                try:
                    await self._browser.close()
                except Exception as close_err:
                    logger.warning("Failed to close browser during cleanup: %s", close_err)
            except Exception as e:
                logger.warning(
                    "Unexpected error on attempt %d/%d: %s. Releasing current browser instance...",
                    attempt_num, max_retries, e
                )
                try:
                    await self._browser.close()
                except Exception as close_err:
                    logger.warning("Failed to close browser during cleanup: %s", close_err)

        if not html_content:
            raise RedditParserException(f"Failed to fetch page after {max_retries} max retries")

        try:
            # 4. Parse and Validate DOM Nodes
            logger.info("Parsing DOM structure...")
            parsed_posts = self._parser.parse_posts(html_content, subreddit)

            # Strict guard check: Ensure no empty datasets are processed or saved
            if not parsed_posts:
                raise DataValidationError(
                    f"No posts extracted from {subreddit}. "
                    "This might indicate layout mismatch, bot blockers, or empty page."
                )

            # Apply score and freshness (Time-to-Live) filtration
            from datetime import datetime, timezone
            now_utc = datetime.now(timezone.utc)
            min_score = self._settings.parser.min_score_threshold
            max_days = self._settings.parser.max_days_old

            filtered_posts = []
            score_discarded_count = 0
            age_discarded_count = 0

            for p in parsed_posts:
                # 1. Filter by score threshold
                if p.score < min_score:
                    score_discarded_count += 1
                    continue

                # 2. Filter by Time-to-Live freshness
                p_created = p.created_utc
                if p_created.tzinfo is None:
                    p_created = p_created.replace(tzinfo=timezone.utc)

                age_days = (now_utc - p_created).total_seconds() / 86400.0
                if age_days > max_days:
                    age_discarded_count += 1
                    continue

                filtered_posts.append(p)

            logger.info(
                "Filtered posts metrics: Parsed total=%d. "
                "Discarded (score < %d)=%d. Discarded (age > %d days)=%d. "
                "Retained posts=%d",
                len(parsed_posts), min_score, score_discarded_count,
                max_days, age_discarded_count, len(filtered_posts)
            )

            if not filtered_posts:
                raise DataValidationError(
                    f"All {len(parsed_posts)} items were filtered out due to score or freshness constraints."
                )

            # 5. Save Validated Items
            logger.info("Persisting validated records...")
            filename_prefix = f"subreddit_{subreddit.lower()}"
            saved_path = await self._storage.save_posts(filtered_posts, filename_prefix)
            logger.info("Successfully persisted data batch to: %s", saved_path)

            return ParserExecutionResult(
                subreddit=subreddit,
                total_found=len(parsed_posts),
                parsed_successfully=len(filtered_posts),
                posts=filtered_posts
            )

        except RedditParserException as rpe:
            logger.critical("Known Pipeline Error during execution: %s", rpe)
            raise
        except Exception as e:
            logger.critical("Unexpected internal failure in scraping pipeline: %s", e, exc_info=True)
            raise RedditParserException(f"Pipeline crashed due to unexpected error: {e}") from e
        finally:
            logger.info("Releasing browser resources...")
            try:
                await self._browser.close()
            except Exception as e:
                logger.warning("Error encountered while closing browser resource: %s", e)

    async def run_global_search(self, query: str) -> ParserExecutionResult:
        """Execute a global search across Reddit.

        Navigates to search page, fetches dynamic DOM, parses elements, 
        and persists output if it contains verified records.

        Args:
            query (str): The search query phrase.

        Returns:
            ParserExecutionResult: Validated execution log with stored posts.
        """
        import urllib.parse
        url = f"https://www.reddit.com/search/?q={urllib.parse.quote(query)}&sort=new"
        logger.info("Starting global search pipeline for query: %s (URL: %s)", query, url)

        import os
        # Safety Alert: Ensure proxy configuration exists, else raise immediate exception
        proxy_server = os.getenv("PROXY_SERVER") or self._settings.browser.proxy_server
        if not proxy_server:
            raise RedditParserException(
                "Security Alert: Proxy-Cheap configuration not found in .env or settings. "
                "Aborting execution to prevent real IP exposure."
            )

        logger.info("Initializing connection using Proxy-Cheap configuration from .env...")
        max_retries = self._settings.parser.max_retries
        html_content = None

        for attempt in range(max_retries):
            attempt_num = attempt + 1
            logger.info("Connection attempt %d/%d...", attempt_num, max_retries)

            try:
                # 1. Initialize Browser
                await self._browser.initialize()

                # 2. Fetch DOM HTML Content
                logger.info("Fetching webpage DOM contents...")
                html_content = await self._browser.fetch_page_html(url)

                if html_content and len(html_content.strip()) >= 500:
                    logger.info("Successfully fetched working HTML content on attempt %d.", attempt_num)
                    break
                else:
                    raise BrowserServiceError("Returned HTML content is empty or unexpectedly short.")

            except BrowserServiceError as bse:
                logger.warning(
                    "BrowserServiceError on attempt %d/%d: %s. Releasing current browser instance...",
                    attempt_num, max_retries, bse
                )
                try:
                    await self._browser.close()
                except Exception as close_err:
                    logger.warning("Failed to close browser during cleanup: %s", close_err)
            except Exception as e:
                logger.warning(
                    "Unexpected error on attempt %d/%d: %s. Releasing current browser instance...",
                    attempt_num, max_retries, e
                )
                try:
                    await self._browser.close()
                except Exception as close_err:
                    logger.warning("Failed to close browser during cleanup: %s", close_err)

        if not html_content:
            raise RedditParserException(f"Failed to fetch page after {max_retries} max retries")

        try:
            # 4. Parse and Validate DOM Nodes
            logger.info("Parsing DOM structure...")
            parsed_posts = self._parser.parse_posts(html_content, "global")

            # Strict guard check: Ensure no empty datasets are processed or saved
            if not parsed_posts:
                raise DataValidationError(
                    f"No posts extracted for query: {query}. "
                    "This might indicate layout mismatch, bot blockers, or empty page."
                )

            # Apply score and freshness (Time-to-Live) filtration
            from datetime import datetime, timezone
            now_utc = datetime.now(timezone.utc)
            min_score = self._settings.parser.min_score_threshold
            max_days = self._settings.parser.max_days_old

            filtered_posts = []
            score_discarded_count = 0
            age_discarded_count = 0

            for p in parsed_posts:
                # 1. Filter by score threshold
                if p.score < min_score:
                    score_discarded_count += 1
                    continue

                # 2. Filter by Time-to-Live freshness
                p_created = p.created_utc
                if p_created.tzinfo is None:
                    p_created = p_created.replace(tzinfo=timezone.utc)

                age_days = (now_utc - p_created).total_seconds() / 86400.0
                if age_days > max_days:
                    age_discarded_count += 1
                    continue

                filtered_posts.append(p)

            logger.info(
                "Filtered posts metrics: Parsed total=%d. "
                "Discarded (score < %d)=%d. Discarded (age > %d days)=%d. "
                "Retained posts=%d",
                len(parsed_posts), min_score, score_discarded_count,
                max_days, age_discarded_count, len(filtered_posts)
            )

            if not filtered_posts:
                raise DataValidationError(
                    f"All {len(parsed_posts)} items were filtered out due to score or freshness constraints."
                )

            # 5. Save Validated Items
            logger.info("Persisting validated records...")
            safe_query = "".join(c if c.isalnum() else "_" for c in query.lower())
            filename_prefix = f"global_search_{safe_query}"
            saved_path = await self._storage.save_posts(filtered_posts, filename_prefix)
            logger.info("Successfully persisted data batch to: %s", saved_path)

            return ParserExecutionResult(
                subreddit=f"search_{query}",
                total_found=len(parsed_posts),
                parsed_successfully=len(filtered_posts),
                posts=filtered_posts
            )

        except RedditParserException as rpe:
            logger.critical("Known Pipeline Error during execution: %s", rpe)
            raise
        except Exception as e:
            logger.critical("Unexpected internal failure in scraping pipeline: %s", e, exc_info=True)
            raise RedditParserException(f"Pipeline crashed due to unexpected error: {e}") from e
        finally:
            logger.info("Releasing browser resources...")
            try:
                await self._browser.close()
            except Exception as e:
                logger.warning("Error encountered while closing browser resource: %s", e)
