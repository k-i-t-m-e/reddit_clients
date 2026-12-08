"""Reddit Parser Main Executable.

Entry point runner. Instantiates the Dependency Injection containers,
sets up log configurations, wires up components, and invokes the orchestrator.
"""

import sys
import asyncio
import logging

from reddit_parser.config.settings import ParserSettings
from reddit_parser.config.selectors import RedditDOMSelectors
from reddit_parser.exceptions.custom_exceptions import RedditParserException

# Infrastructure implementations
from reddit_parser.infrastructure.playwright_browser import PlaywrightBrowserService
from reddit_parser.infrastructure.bs4_parser import BS4ParserService
from reddit_parser.infrastructure.local_storage import LocalStorageService

# Orchestrator core
from reddit_parser.core.orchestrator import RedditParserOrchestrator

logger = logging.getLogger("RedditParserRunner")


async def main() -> int:
    """Wire dependencies, configure parsing session, and run orchestration."""
    print("====================================================================")
    print("              B2B Reddit Parser Orchestrator Engine                ")
    print("====================================================================")

    # 1. Load Configurations (Defaulting to config classes)
    settings = ParserSettings()
    selectors = RedditDOMSelectors()

    # Optional modifications (demonstrating custom overrides)
    settings.parser.min_score_threshold = 10
    settings.storage.output_directory = "./reddit_outputs"

    # 2. Instantiate and Inject Infrastructure Dependencies
    browser_service = PlaywrightBrowserService(settings=settings)
    parser_service = BS4ParserService(selectors=selectors)
    storage_service = LocalStorageService(settings=settings)

    # 3. Instantiate Orchestrator (Dependency Inversion in practice)
    orchestrator = RedditParserOrchestrator(
        settings=settings,
        browser_service=browser_service,
        dom_parser=parser_service,
        storage_service=storage_service
    )

    target_subreddits = ["restaurantowners", "realtors", "Bookkeeping", "agency", "EtsySellers", "logistics"]
    success_count = 0

    for subreddit in target_subreddits:
        print(f"\n====================================================================")
        print(f"      Starting pipeline for target subreddit: r/{subreddit}")
        print(f"====================================================================")
        try:
            # Run parsing pipeline
            result = await orchestrator.run_subreddit_parsing(subreddit)
            
            print(f"\n[SUCCESS] Scraping for r/{subreddit} completed successfully!")
            print(f"Subreddit:         {result.subreddit}")
            print(f"Total Found:       {result.total_found}")
            print(f"Passed Validation: {result.parsed_successfully}")
            print(f"Timestamp:         {result.timestamp.isoformat()}")
            print("\nVerified post titles captured:")
            for idx, post in enumerate(result.posts, 1):
                print(f" {idx}. [Pain Score: {post.score}] {post.title} (by u/{post.author})")
            success_count += 1
        except Exception as e:
            logger.error("Scraping pipeline failed for subreddit r/%s: %s", subreddit, e)
            print(f"\n[ERROR] Scraping failed for r/{subreddit}: {e}", file=sys.stderr)

    # Global Search Mode
    search_queries = [
        "wasting hours on manual",
        "tired of data entry",
        "client nightmare automate",
        "manual spreadsheets bottleneck"
    ]
    global_success_count = 0

    for query in search_queries:
        print(f"\n====================================================================")
        print(f"      Starting Global Search pipeline for query: \"{query}\"")
        print(f"====================================================================")
        try:
            # Run global search pipeline
            result = await orchestrator.run_global_search(query)
            
            print(f"\n[SUCCESS] Global Search for \"{query}\" completed successfully!")
            print(f"Query Result ID:   {result.subreddit}")
            print(f"Total Found:       {result.total_found}")
            print(f"Passed Validation: {result.parsed_successfully}")
            print(f"Timestamp:         {result.timestamp.isoformat()}")
            print("\nVerified search post titles captured:")
            for idx, post in enumerate(result.posts, 1):
                print(f" {idx}. [Pain Score: {post.score}] {post.title} (by u/{post.author}) in {post.subreddit}")
            global_success_count += 1
        except Exception as e:
            logger.error("Global search pipeline failed for query \"%s\": %s", query, e)
            print(f"\n[ERROR] Global Search failed for \"{query}\": {e}", file=sys.stderr)

    print(f"\n====================================================================")
    print(f"  All pipelines executed.")
    print(f"  Successfully completed subreddits: {success_count}/{len(target_subreddits)}")
    print(f"  Successfully completed global search queries: {global_success_count}/{len(search_queries)}")
    print(f"====================================================================")
    return 0 if (success_count > 0 or global_success_count > 0) else 1


if __name__ == "__main__":
    # Run the async orchestration loop
    exit_code = asyncio.run(main())
    sys.exit(exit_code)
