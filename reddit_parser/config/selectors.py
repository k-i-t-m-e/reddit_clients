"""DOM Selectors Configuration.

Separates DOM layout details and CSS/XPath selectors from parsing code logic
to allow quick adjustments when the website design updates.
"""

from pydantic import BaseModel, Field


class PostSelectors(BaseModel):
    """CSS selectors targeting specific elements in a Reddit post element."""
    post_container: str = Field(default="shreddit-post", description="Root element tag or selector for posts")
    title: str = Field(default="[post-title]", description="Selector for post title text")
    author: str = Field(default="a[author]", description="Selector for author username link")
    score: str = Field(default="shreddit-post", description="Element holding score attributes")
    score_attribute: str = Field(default="score", description="HTML attribute name containing raw score")
    post_url: str = Field(default="a[href*='/r/']", description="Selector containing post slug or url")
    created_timestamp: str = Field(default="time[datetime]", description="Selector for timestamp element")
    content: str = Field(default="[slot='text-body']", description="Selector for post body/content text")


class SubredditSelectors(BaseModel):
    """Selectors for Subreddit-specific index pages."""
    posts_feed_container: str = Field(default="main", description="Main feed content container selector")
    empty_feed_marker: str = Field(default="[data-testid='empty-feed']", description="Marker indicating no results found")


class RedditDOMSelectors(BaseModel):
    """Global DOM mapping configuration."""
    post: PostSelectors = Field(default_factory=PostSelectors)
    subreddit: SubredditSelectors = Field(default_factory=SubredditSelectors)
