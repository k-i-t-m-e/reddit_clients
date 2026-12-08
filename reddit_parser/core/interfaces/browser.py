"""Browser Service Interface.

Defines the contract for raw page retrieval and DOM interactions (e.g. scrolling, waiting).
"""

from abc import ABC, abstractmethod


class IBrowserService(ABC):
    """Abstract interface defining required actions for the network/browser layer."""

    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the browser, launch processes, and setup contexts."""
        pass

    @abstractmethod
    async def fetch_page_html(self, url: str) -> str:
        """Fetch the raw HTML from the target URL after dynamic elements load.

        Args:
            url (str): Target webpage URL.

        Returns:
            str: Raw HTML body string.

        Raises:
            BrowserServiceError: If browser fails to load the page due to network or blocker issues.
        """
        pass

    @abstractmethod
    async def close(self) -> None:
        """Release all active tabs, contexts, and close browser processes cleanly."""
        pass
