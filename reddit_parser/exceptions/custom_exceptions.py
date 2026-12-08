"""Custom exceptions for the B2B Reddit Parser.

This module defines the exception hierarchy for handling network errors,
layout variations/updates, validation failures, and storage errors.
"""

class RedditParserException(Exception):
    """Base exception for all errors in the Reddit Parser system."""
    pass


class BrowserServiceError(RedditParserException):
    """Raised when there is an issue with the browser or network layer (e.g., timeouts, blocks, HTTP errors)."""
    pass


class DOMParserError(RedditParserException):
    """Base exception for page structure and parsing issues."""
    pass


class LayoutChangedError(DOMParserError):
    """Raised when the expected DOM structure has changed and the parser cannot locate elements."""
    pass


class DataValidationError(RedditParserException):
    """Raised when parsed data fails validation (e.g. empty fields, incorrect formats)."""
    pass


class StorageError(RedditParserException):
    """Raised when data cannot be written to or read from the persistence layer."""
    pass
