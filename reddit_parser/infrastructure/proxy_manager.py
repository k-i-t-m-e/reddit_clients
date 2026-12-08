"""Asocks Proxy Manager Service.

Downloads a list of paid residential proxies from Asocks and validates them 
asynchronously using lightweight HTTP requests to maintain a fresh, working proxy pool.
"""

import logging
import asyncio
from typing import List, Optional
import aiohttp

logger = logging.getLogger("AsocksProxyManager")


class AsocksProxyManager:
    """Manages downloading, caching, and validation of Asocks residential proxies."""

    API_URL = "https://asocks-list.org/rAIc84fljy0sqBE7lRvL8hxQ8WXzaotn.txt?limit=100&type=res&template_id=3"
    VALIDATION_URL = "https://www.reddit.com/r/Python.json"

    def __init__(self, validation_timeout: int = 4):
        """Initialize the Proxy Manager.

        Args:
            validation_timeout (int): Timeout in seconds for validating a proxy.
        """
        self._validation_timeout = validation_timeout
        self._proxies: List[str] = []
        self._current_index = 0
        self._failed_ips = set()  # Set of blacklisted failed exit IPs (hostnames)

    def report_failure(self, proxy_url: str) -> None:
        """Blacklist a proxy server IP that failed during real-world browser usage."""
        try:
            from urllib.parse import urlparse
            parsed = urlparse(proxy_url)
            if parsed.hostname:
                self._failed_ips.add(parsed.hostname)
                logger.warning("Blacklisted proxy server IP due to connection/rate-limit failure: %s", parsed.hostname)
        except Exception as e:
            logger.error("Failed parsing proxy URL to blacklist: %s", e)

    async def fetch_proxy_pool(self) -> None:
        """Asynchronously download the raw proxy list from the Asocks API provider."""
        logger.info("Fetching Asocks residential proxy list from API provider...")
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(self.API_URL, timeout=10) as response:
                    if response.status != 200:
                        logger.error("Proxy provider returned HTTP status: %d", response.status)
                        return
                    
                    text = await response.text()
                    # Clean and format the proxies (expected form: http://login:pass@ip:port)
                    raw_lines = text.splitlines()
                    self._proxies = [
                        line.strip() for line in raw_lines 
                        if line.strip() and not line.startswith("#")
                    ]
                    
            logger.info("Successfully fetched %d proxies from Asocks.", len(self._proxies))
            self._current_index = 0
            
        except Exception as e:
            logger.error("Failed downloading proxy pool: %s", e)
            self._proxies = []

    async def validate_proxy(self, proxy_url: str) -> bool:
        """Perform a lightweight async GET check with real headers to confirm if a proxy reaches Reddit.

        Args:
            proxy_url (str): Fully formatted proxy URL (e.g. "http://login:pass@ip:port").

        Returns:
            bool: True if the proxy is valid and responsive, False otherwise.
        """
        logger.debug("Validating proxy against Reddit: %s", proxy_url)
        
        try:
            connector = aiohttp.TCPConnector(ssl=False)
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
            }
            async with aiohttp.ClientSession(connector=connector) as session:
                async with session.get(
                    self.VALIDATION_URL,
                    proxy=proxy_url,
                    headers=headers,
                    timeout=aiohttp.ClientTimeout(total=self._validation_timeout),
                    allow_redirects=True
                ) as response:
                    # We expect HTTP 200 from Reddit to confirm the proxy is not blocked
                    if response.status == 200:
                        logger.info("Proxy %s is valid (HTTP %d)", proxy_url, response.status)
                        return True
                    else:
                        logger.debug("Proxy %s returned HTTP %d on validation", proxy_url, response.status)
                    
        except Exception as e:
            logger.debug("Proxy %s validation failed: %s", proxy_url, e)
            
        return False

    async def get_working_proxy(self) -> Optional[str]:
        """Iterates through the proxy list to find and return the first valid, responsive proxy.

        If the pool is empty or all elements are exhausted, re-fetches the list once.

        Returns:
            Optional[str]: Fully formatted proxy URL (e.g. "http://login:pass@ip:port") or None if none found.
        """
        if not self._proxies:
            await self.fetch_proxy_pool()

        if not self._proxies:
            logger.warning("No proxies available in pool.")
            return None

        attempts = 0
        max_attempts = min(len(self._proxies), 40)  # Stop after checking 40 proxies to avoid hanging forever
        logger.info("Scanning for a working proxy (Max checks: %d)...", max_attempts)

        while attempts < max_attempts:
            if self._current_index >= len(self._proxies):
                self._current_index = 0

            proxy_url = self._proxies[self._current_index]
            self._current_index += 1
            attempts += 1

            # Skip proxy configurations sharing the same blacklisted/failed IP
            try:
                from urllib.parse import urlparse
                parsed = urlparse(proxy_url)
                if parsed.hostname in self._failed_ips:
                    logger.debug("Skipping blacklisted failed proxy IP: %s", parsed.hostname)
                    continue
            except Exception:
                pass

            is_working = await self.validate_proxy(proxy_url)
            if is_working:
                return proxy_url

        # If pool was exhausted and none worked, try re-fetching once
        logger.warning("Exhausted check limit without finding a working proxy. Attempting to refresh pool...")
        await self.fetch_proxy_pool()
        
        if self._proxies:
            proxy_url = self._proxies[0]
            is_working = await self.validate_proxy(proxy_url)
            if is_working:
                return proxy_url

        return None
