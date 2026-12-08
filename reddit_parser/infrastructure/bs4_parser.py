"""BeautifulSoup DOM Parser Service for B2B Lead Generation.

Parses DOM structure of page extracts using BS4 libraries, retrieves key lead metadata 
(title, content, author, URL), and performs custom pain points scoring (Pain Scoring) 
to classify high-value customer needs.
"""

import logging
from typing import List
from datetime import datetime

# Import bs4 safely
try:
    from bs4 import BeautifulSoup, Tag
except ImportError:
    BeautifulSoup = None

from reddit_parser.core.interfaces.parser import IDOMParser
from reddit_parser.config.selectors import RedditDOMSelectors
from reddit_parser.models.data_models import RedditPost
from reddit_parser.exceptions.custom_exceptions import LayoutChangedError, DataValidationError

logger = logging.getLogger("BS4ParserService")


from reddit_parser.core.scorer import LocalPainScorer


class BS4Parser(IDOMParser):
    """BeautifulSoup 4 parser implementation for parsing and scoring Reddit leads."""

    def __init__(self, selectors: RedditDOMSelectors):
        """Initialize DOM parser selectors and AI-based qualification scorer.

        Args:
            selectors (RedditDOMSelectors): Isolated selector configurations.
        """
        self._selectors = selectors.post
        self._subreddit_selectors = selectors.subreddit
        self._scorer = LocalPainScorer()

    def parse_posts(self, html_content: str, subreddit_name: str) -> List[RedditPost]:
        """Extract and structure data from HTML strings.

        Args:
            html_content (str): Web page HTML content.
            subreddit_name (str): Subreddit name string.

        Returns:
            List[RedditPost]: Extracted and validated post items.
        """
        if BeautifulSoup is None:
            logger.warning("BeautifulSoup 4 package is not installed. Running parser in dry-run emulation mode.")
            return self._emulate_parsing(html_content, subreddit_name)

        soup = BeautifulSoup(html_content, "html.parser")
        
        # Check if page reports empty feed markers or layout shift
        feed_marker = soup.select_one(self._subreddit_selectors.posts_feed_container)
        if not feed_marker:
            raise LayoutChangedError(
                f"Could not locate main container selector: '{self._subreddit_selectors.posts_feed_container}'. "
                "The page structure may have changed."
            )

        post_nodes = soup.select(self._selectors.post_container)
        is_search_page = False
        if not post_nodes:
            # Fallback to search results selectors
            post_nodes = soup.select('[data-testid="search-sdui-post"]')
            if post_nodes:
                is_search_page = True
            else:
                # Check if there is an empty feed warning, indicating no data was returned
                empty_feed = soup.select_one(self._subreddit_selectors.empty_feed_marker)
                if empty_feed:
                    logger.info("Reddit reported empty feed for subreddit %s", subreddit_name)
                    return []
                
                # If no elements are found at all, raise a LayoutChangedError to trigger alerts
                raise LayoutChangedError(
                    f"No post cards found matching tag '{self._selectors.post_container}' or search selector. "
                    "Possible DOM selector mismatch or page layout redesign."
                )

        parsed_list: List[RedditPost] = []
        for index, node in enumerate(post_nodes, start=1):
            try:
                post = self._parse_single_node(node, subreddit_name, index)
                parsed_list.append(post)
            except DataValidationError as dve:
                logger.warning("Skipping element index %d due to strict schema failure: %s", index, dve)
            except Exception as e:
                logger.warning("Failed parsing element %d due to unexpected layout mismatch: %s", index, e)

        return parsed_list

    def _parse_single_node(self, node: Tag, subreddit: str, idx: int) -> RedditPost:
        """Parse structured elements from a single card node defensively."""
        # Check if it is a search results post node
        is_search_node = node.name == "search-telemetry-tracker" or node.get("data-testid") == "search-sdui-post"
        
        context_data = {}
        if is_search_node:
            context_str = node.get("data-faceplate-tracking-context")
            if context_str:
                try:
                    import json
                    context_data = json.loads(context_str)
                except Exception:
                    pass

        # 1. Safe Title Extraction
        title_text = ""
        if is_search_node and context_data:
            title_text = context_data.get("post", {}).get("title") or ""
        
        if not title_text:
            title_el = node.select_one(self._selectors.title) or node.select_one('[data-testid="post-title"]')
            if title_el:
                title_text = title_el.get("post-title") or title_el.get("aria-label") or title_el.text.strip()
            if not title_text:
                title_text = node.get("post-title") or ""
        
        title_text = title_text.strip()
        if not title_text:
            raise DataValidationError(f"Empty title string captured at index {idx}")

        # 2. Safe Body Content Extraction
        content_text = ""
        if not is_search_node:
            content_el = node.select_one(self._selectors.content)
            content_text = content_el.text.strip() if content_el else ""

        # 3. Safe Author Extraction
        author_name = ""
        if is_search_node and context_data:
            author_name = context_data.get("profile", {}).get("name") or ""
            
        if not author_name:
            author_el = node.select_one(self._selectors.author)
            author_name = author_el.text.strip() if author_el else ""
            if not author_name:
                author_name = node.get("author") or "unknown_author"
        author_name = author_name.strip()

        # 4. Safe URL Extraction
        url_path = ""
        url_el = node.select_one(self._selectors.post_url) or node.select_one('[data-testid="post-title"]')
        if url_el:
            url_path = url_el.get("href") or ""
        if not url_path and is_search_node and context_data:
            post_id_raw = context_data.get("post", {}).get("id", "")
            subreddit_raw = context_data.get("subreddit", {}).get("name", subreddit)
            url_path = f"/r/{subreddit_raw}/comments/{post_id_raw.replace('t3_', '')}"
            
        url_path = url_path.strip()
        if url_path.startswith("/"):
            url_path = f"https://www.reddit.com{url_path}"

        # 5. Timestamp Extraction
        time_el = node.select_one(self._selectors.created_timestamp) or node.select_one('faceplate-timeago') or node.select_one('time')
        dt_utc = datetime.utcnow()
        if time_el:
            if time_el.get("datetime"):
                try:
                    dt_utc = datetime.fromisoformat(time_el.get("datetime").replace("Z", "+00:00"))
                except ValueError:
                    pass
            elif time_el.get("ts"):
                try:
                    ts_val = float(time_el.get("ts")) / 1000.0
                    from datetime import timezone
                    dt_utc = datetime.fromtimestamp(ts_val, tz=timezone.utc)
                except Exception:
                    pass

        # 6. Unique Post ID Extraction
        post_id = ""
        if is_search_node and context_data:
            post_id = context_data.get("post", {}).get("id") or ""
        if not post_id:
            post_id = node.get("id") or node.get("data-thingid") or f"mock_post_id_{idx}"

        # 7. Core Business Logic: B2B Pain Scoring with AI validator
        combined_text = f"{title_text} {content_text}"
        pain_score = self._scorer.analyze_text(combined_text)
        logger.debug("Post ID %s Pain Score calculated: %d", post_id, pain_score)

        final_subreddit = subreddit
        if is_search_node and context_data:
            final_subreddit = context_data.get("subreddit", {}).get("name") or subreddit

        return RedditPost(
            post_id=post_id,
            title=title_text,
            content=content_text,
            author=author_name,
            score=pain_score,
            url=url_path,
            created_utc=dt_utc,
            subreddit=f"r/{final_subreddit.replace('r/', '')}"
        )

    def _calculate_pain_score(self, text: str) -> int:
        """Analyze text to calculate B2B customer pain score based on trigger phrases.

        Args:
            text (str): Combined title and body text of the post.

        Returns:
            int: Calculated pain score.
        """
        if not text:
            return 0

        text_lower = text.lower()
        score = 0

        triggers = {
            "tired of": 20,
            "hours doing": 20,
            "tedious": 20,
            "custom solution": 20,
            "bottleneck": 20,
            "manual": 10,
            "spreadsheets": 10,
            "hate": 10,
            "automate": 10,
            "too slow": 10,
            "expensive": 10,
            "nightmare": 20,
            "data entry": 10,
            "wasting time": 20,
            "overwhelmed": 10,
            "pulling my hair out": 20,
            "buggy": 10
        }

        for phrase, value in triggers.items():
            count = text_lower.count(phrase)
            if count > 0:
                score += value * count
                logger.debug("Matched pain trigger '%s' (%d times) -> added %d points", phrase, count, value * count)

        return score

    def _emulate_parsing(self, html_content: str, subreddit_name: str) -> List[RedditPost]:
        """Alternative mock simulation when BS4 dependencies are omitted."""
        logger.info("BS4 absent. Emulating success dataset generation...")
        
        demo_posts = [
            {
                "post_id": "t3_demo1",
                "title": "Tired of manual data entry in spreadsheets. Any automation custom solution?",
                "content": "I spend hours doing copy paste every day. It is hate and tedious, bottleneck is too slow.",
                "author": "frustrated_operator",
                "url": "https://www.reddit.com/r/Python/comments/demo1/manual_spreadsheets/",
                "created_utc": datetime.utcnow()
            },
            {
                "post_id": "t3_demo2",
                "title": "Clean architecture patterns in enterprise Python apps",
                "content": "Is there a good manual or book to design DDD applications using FastAPI?",
                "author": "clean_coder",
                "url": "https://www.reddit.com/r/Python/comments/demo2/fastapi_ddd/",
                "created_utc": datetime.utcnow()
            }
        ]

        parsed: List[RedditPost] = []
        for idx, item in enumerate(demo_posts, 1):
            combined_text = f"{item['title']} {item['content']}"
            score = self._scorer.analyze_text(combined_text)
            parsed.append(
                RedditPost(
                    post_id=item["post_id"],
                    title=item["title"],
                    content=item["content"],
                    author=item["author"],
                    score=score,
                    url=item["url"],
                    created_utc=item["created_utc"],
                    subreddit=f"r/{subreddit_name}"
                )
            )

        return parsed


# Backward Compatibility Alias
BS4ParserService = BS4Parser
