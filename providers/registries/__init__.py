"""Registry implementations for provider capability manifests.

For mcp-consultant, only Gemini and OpenAI are supported.
"""

from .gemini import GeminiModelRegistry
from .openai import OpenAIModelRegistry

__all__ = [
    "GeminiModelRegistry",
    "OpenAIModelRegistry",
]
