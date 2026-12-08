"""Playwright Browser Service.

Handles secure browser launching, proxy integration, stealth tactics to avoid 
detection, and simulated human interactions like scrolling and mutation waiting.
"""

import asyncio
import logging
import random
from typing import Optional
from urllib.parse import urlparse, unquote

from playwright.async_api import async_playwright, Page, Browser, BrowserContext
from playwright_stealth import Stealth
from fake_useragent import UserAgent

from reddit_parser.core.interfaces.browser import IBrowserService
from reddit_parser.config.settings import ParserSettings
from reddit_parser.exceptions.custom_exceptions import BrowserServiceError

logger = logging.getLogger("PlaywrightBrowserService")


class PlaywrightBrowserService(IBrowserService):
    """Concrete Playwright implementation of IBrowserService.

    Equipped with anti-scraping countermeasures including user-agent rotation, 
    stealth-mode injection, and human-like scroll behavior.
    """

    def __init__(self, settings: ParserSettings):
        """Initialize service dependencies and settings.

        Args:
            settings (ParserSettings): Global system configurations.
        """
        self._settings = settings.browser
        self._scroll_settings = settings.parser
        self._playwright = None
        self._browser = None
        self._context = None

    def get_random_proxy(self) -> Optional[dict]:
        """Load a random proxy from proxies.txt and parse it into Playwright format."""
        import os
        import random
        
        proxies_file = "proxies.txt"
        if not os.path.exists(proxies_file):
            logger.warning("proxies.txt not found. Cannot rotate proxies locally.")
            return None
            
        try:
            with open(proxies_file, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip() and not line.strip().startswith("#")]
                
            if not lines:
                logger.warning("proxies.txt is empty.")
                return None
                
            raw_proxy = random.choice(lines)
            logger.info("Selected random proxy from local pool: %s", raw_proxy.split("@")[1] if "@" in raw_proxy else raw_proxy)
            
            # Format: USERNAME:PASSWORD@HOST:PORT
            if "@" in raw_proxy:
                left, right = raw_proxy.split("@", 1)
                username, password = left.split(":", 1)
                server = f"http://{right}"
                return {
                    "server": server,
                    "username": username,
                    "password": password
                }
            else:
                logger.warning("Invalid proxy format in proxies.txt: %s. Expected USERNAME:PASSWORD@HOST:PORT", raw_proxy)
                return None
        except Exception as e:
            logger.error("Failed to read or parse proxies.txt: %s", e)
            return None

    async def initialize(self) -> None:
        """Initialize the Playwright runner, configure rotated proxies, and setup contexts."""
        logger.info("Starting Playwright automation engine...")
        
        try:
            # 1. Start Playwright
            self._playwright = await async_playwright().start()
            Stealth().hook_playwright_context(self._playwright)

            # 2. Configure Rotated Proxy (Step 2 & 3)
            proxy_config = self.get_random_proxy()
            if not proxy_config:
                raise BrowserServiceError(
                    "Security Alert: Valid proxy session not found in proxies.txt. "
                    "Aborting connection initialization to prevent raw IP leak."
                )

            # 3. Launch Browser with the selected proxy session (Step 3)
            self._browser = await self._playwright.chromium.launch(
                headless=self._settings.headless,
                proxy=proxy_config,
                args=["--disable-blink-features=AutomationControlled"]
            )

            # 4. Remove custom User-Agent to avoid TLS fingerprint mismatch
            # We let Playwright use the default Chromium User-Agent. 
            # playwright-stealth will automatically remove "Headless" from it.

            # 5. Create Isolated Browser Context
            self._context = await self._browser.new_context(
                viewport={"width": 1280, "height": 800},
                device_scale_factor=1,
                is_mobile=False,
                has_touch=False,
                locale="en-US",
                timezone_id="America/New_York",
                extra_http_headers={
                    "Accept-Language": "en-US,en;q=0.9",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
                    "Upgrade-Insecure-Requests": "1"
                }
            )
            
            logger.info("Playwright context initialized with anti-detection headers.")
            
        except Exception as e:
            logger.critical("Failed to launch Playwright browser: %s", e)
            await self.close()
            raise BrowserServiceError(f"Playwright initialization failure: {e}") from e

    async def fetch_page_html(self, url: str) -> str:
        """Navigate to the target URL, emulate human scrolling, and retrieve validated HTML.

        Args:
            url (str): Target webpage URL.

        Returns:
            str: Raw HTML body string.

        Raises:
            BrowserServiceError: If page loading fails or blocking page is detected.
        """
        if not self._context:
            raise BrowserServiceError("Browser context is uninitialized. Call initialize() first.")

        logger.info("Opening new isolated browser tab for: %s", url)
        
        try:
            # 1. Create page (Stealth is automatically applied by hooked context)
            page = await self._context.new_page()
            
            # Step 3: Block heavy traffic (КРИТИЧЕСКИ ВАЖНО)
            await page.route("**/*", lambda route: route.abort() 
                if route.request.resource_type in ["image", "media", "font", "stylesheet"] 
                else route.continue_()
            )
            
            page.set_default_timeout(self._settings.timeout_ms)

            # 2. Navigate and wait for page to render
            logger.info("Navigating to target URL: %s", url)
            response = await page.goto(url, wait_until=self._settings.wait_until, timeout=60000)
            logger.info("Waiting 3 seconds for React hydration and dynamic content to settle...")
            await page.wait_for_timeout(3000) # Жесткая пауза
            
            if not response:
                raise BrowserServiceError(f"No response received from {url}")
            
            if response.status >= 400:
                raise BrowserServiceError(f"HTTP Error {response.status} returned from {url}")

            # 3. Check for immediate blocking pages (Cloudflare, Rate-limits, redirection)
            await self._check_blocking_markers(page, url)

            # 4. Emulate smooth human scrolling for lazy load (Infinite Scroll)
            await self._emulate_human_scrolling(page)

            # 5. Validate final DOM structure one more time post-scroll
            await self._check_blocking_markers(page, url)

            # 6. Extract dynamic HTML
            html_content = await page.content()
            await page.close()
            
            return html_content

        except BrowserServiceError:
            raise
        except Exception as e:
            logger.error("Error occurred while fetching HTML content: %s", e, exc_info=True)
            raise BrowserServiceError(f"Failed fetching or parsing DOM structure: {e}") from e

    async def _check_blocking_markers(self, page: Page, url: str) -> None:
        """Inspect the current page DOM and title for bot challenges or rate limiting."""
        title = await page.title()
        content = await page.content()
        
        # 1. Cloudflare Challenges
        if "cloudflare" in content.lower() or "cf-challenge" in content or "just a moment..." in title.lower():
            logger.error("Cloudflare challenge page detected on %s", url)
            raise BrowserServiceError("Access blocked by Cloudflare anti-bot security protection.")

        # 2. Too Many Requests / Rate Limits
        if "too many requests" in content.lower() or "over overloaded" in content.lower():
            logger.error("HTTP 429 Too Many Requests detected on %s", url)
            raise BrowserServiceError("Access blocked by Reddit: Rate limit exceeded (HTTP 429).")

        # 3. Human Verification / Captchas
        if "are you a robot" in content.lower() or "verify you are human" in content.lower():
            logger.error("Reddit Captcha challenge triggered on %s", url)
            raise BrowserServiceError("Access blocked: Human verification challenge encountered.")

        # 4. Forced Auth Walls
        if "login" in page.url.lower() and "login" in title.lower():
            logger.error("Reddit forced redirection to login page for %s", url)
            raise BrowserServiceError("Access blocked: Reddit redirected parser to login auth wall.")

        # 5. Network Security Block Page (served with HTTP 200)
        if "blocked by network security" in content.lower():
            logger.error("Reddit network security block page detected on %s", url)
            raise BrowserServiceError("Access blocked by Reddit: Blocked by network security.")

    async def _emulate_human_scrolling(self, page: Page) -> None:
        """Simulate human-like dynamic scrolling and wait for lazy-loaded React DOM elements."""
        max_scroll_retries = self._scroll_settings.scroll_retry_count
        logger.info("Starting human scroll simulation. Max scrolls: %d", max_scroll_retries)

        previous_height = await page.evaluate("document.body.scrollHeight")
        
        for iteration in range(1, max_scroll_retries + 1):
            # Calculate a random human-like scroll distance
            # Reddit post grids are highly dynamic, scrolling by random chunks mirrors human viewport actions
            scroll_delta = random.randint(400, 800)
            
            logger.debug("Scroll iteration %d: Scrolling down by %d px", iteration, scroll_delta)
            
            # Smooth scroll execution using javascript API
            await page.evaluate(f"window.scrollBy({{top: {scroll_delta}, behavior: 'smooth'}})")
            
            # Micro-pause mimicking human reading/reaction times (between 0.4 and 1.1 seconds)
            sleep_duration = random.uniform(0.4, 1.1)
            await asyncio.sleep(sleep_duration)
            
            # Every few scrolls, perform a longer pause or mouse shake simulator to disrupt bot-patterns
            if iteration % 3 == 0:
                logger.debug("Simulating mouse pause trigger...")
                # Hover random location on page viewport
                try:
                    await page.mouse.move(random.randint(100, 600), random.randint(100, 600))
                except Exception:
                    pass
                await asyncio.sleep(random.uniform(0.8, 1.5))

            # Wait for any network or DOM mutations to finish loading components
            try:
                current_height = await page.evaluate("document.body.scrollHeight")
                if current_height > previous_height:
                    logger.info("New content lazy-loaded. Scroll height expanded to %d px", current_height)
                    previous_height = current_height
            except Exception as eval_err:
                logger.warning("Could not calculate dynamic scroll height: %s", eval_err)

    async def close(self) -> None:
        """Release all active tab resources, contexts, and close browser engines cleanly."""
        logger.info("Terminating Playwright browser processes...")
        
        try:
            if self._context:
                await self._context.close()
                self._context = None
                
            if self._browser:
                await self._browser.close()
                self._browser = None
                
            if self._playwright:
                await self._playwright.stop()
                self._playwright = None
                
            logger.info("Playwright processes terminated successfully.")
        except Exception as e:
            logger.warning("Error encountered during Playwright close: %s", e)
