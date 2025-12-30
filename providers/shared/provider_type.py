"""Enumeration describing which backend owns a given model.

For mcp-consultant fork, only Gemini and OpenAI are supported.
"""

from enum import Enum

__all__ = ["ProviderType"]


class ProviderType(Enum):
    """Canonical identifiers for supported provider backends."""

    GOOGLE = "google"
    OPENAI = "openai"
