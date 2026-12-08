"""Configuration Settings Module.

Defines the system, network, and parser limits using dataclasses/Pydantic
for strict environment configuration validation.
"""

import os
from typing import Optional
from pydantic import BaseModel, Field


def load_dotenv(env_path: str = ".env") -> None:
    """Helper to load .env variables manually to avoid external dependencies."""
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        key, val = line.split("=", 1)
                        os.environ[key.strip()] = val.strip()
        except Exception:
            pass


# Automatically load env vars on import
load_dotenv()


class BrowserConfig(BaseModel):
    """Configuration specific to Playwright browser actions."""
    headless: bool = Field(default=False, description="Run browser in headless mode")
    timeout_ms: int = Field(default=30000, ge=1000, description="Network timeout in milliseconds")
    wait_until: str = Field(default="load", description="Playwright page wait event style")
    user_agent: str = Field(
        default="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        description="User agent to mimic real browser"
    )
    proxy_server: Optional[str] = Field(
        default_factory=lambda: os.getenv("PROXY_SERVER"),
        description="Proxy server URI (e.g. http://myproxy.com:8080)"
    )
    proxy_username: Optional[str] = Field(
        default_factory=lambda: os.getenv("PROXY_USERNAME"),
        description="Username for proxy auth"
    )
    proxy_password: Optional[str] = Field(
        default_factory=lambda: os.getenv("PROXY_PASSWORD"),
        description="Password for proxy auth"
    )


class ParsingConfig(BaseModel):
    """Configuration for scraping limits and behaviors."""
    max_posts: int = Field(default=100, gt=0, description="Max posts to parse per subreddit")
    scroll_retry_count: int = Field(default=8, ge=0, description="Number of scrolls to perform for lazy loading")
    min_score_threshold: int = Field(default=0, description="Minimum upvote score to store")
    max_retries: int = Field(default=3, ge=1, description="Number of connection retries before failing")
    max_days_old: int = Field(default=7, ge=1, description="Max age in days for post freshness validation")


class StorageConfig(BaseModel):
    """Configuration for storage layer."""
    output_directory: str = Field(default="./data", description="Directory to save parser outputs")
    file_format: str = Field(default="json", description="File format for storage (e.g. json, csv)")


class ParserSettings(BaseModel):
    """Global configuration orchestrator."""
    browser: BrowserConfig = Field(default_factory=BrowserConfig)
    parser: ParsingConfig = Field(default_factory=ParsingConfig)
    storage: StorageConfig = Field(default_factory=StorageConfig)
    debug: bool = Field(default=False)
