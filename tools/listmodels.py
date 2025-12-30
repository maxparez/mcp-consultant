"""
List Models Tool - Display all available models organized by provider

This tool provides a comprehensive view of all AI models available in the system,
organized by their provider (Gemini, OpenAI).
It shows which providers are configured and what models can be used.
"""

import logging
from typing import Any, Optional

from mcp.types import TextContent

from tools.models import ToolModelCategory, ToolOutput
from tools.shared.base_models import ToolRequest
from tools.shared.base_tool import BaseTool
from utils.env import get_env

logger = logging.getLogger(__name__)


class ListModelsTool(BaseTool):
    """
    Tool for listing all available AI models organized by provider.

    This tool helps users understand:
    - Which providers are configured (have API keys)
    - What models are available from each provider
    - Model aliases and their full names
    - Context window sizes and capabilities
    """

    def get_name(self) -> str:
        return "listmodels"

    def get_description(self) -> str:
        return "Shows which AI model providers are configured, available model names, their aliases and capabilities."

    def get_input_schema(self) -> dict[str, Any]:
        """Return the JSON schema for the tool's input"""
        return {
            "type": "object",
            "properties": {},
            "required": [],
            "additionalProperties": False,
        }

    def get_annotations(self) -> Optional[dict[str, Any]]:
        """Return tool annotations indicating this is a read-only tool"""
        return {"readOnlyHint": True}

    def get_system_prompt(self) -> str:
        """No AI model needed for this tool"""
        return ""

    def get_request_model(self):
        """Return the Pydantic model for request validation."""
        return ToolRequest

    def requires_model(self) -> bool:
        return False

    async def prepare_prompt(self, request: ToolRequest) -> str:
        """Not used for this utility tool"""
        return ""

    def format_response(self, response: str, request: ToolRequest, model_info: Optional[dict] = None) -> str:
        """Not used for this utility tool"""
        return response

    async def execute(self, arguments: dict[str, Any]) -> list[TextContent]:
        """
        List all available models organized by provider.

        This overrides the base class execute to provide direct output without AI model calls.

        Args:
            arguments: Standard tool arguments (none required)

        Returns:
            Formatted list of models by provider
        """
        from providers.registry import ModelProviderRegistry
        from providers.shared import ProviderType
        from utils.model_restrictions import get_restriction_service

        output_lines = ["# Available AI Models\n"]

        restriction_service = get_restriction_service()
        restricted_models_by_provider: dict[ProviderType, list[str]] = {}

        if restriction_service:
            restricted_map = ModelProviderRegistry.get_available_models(respect_restrictions=True)
            for model_name, provider_type in restricted_map.items():
                restricted_models_by_provider.setdefault(provider_type, []).append(model_name)

        # Map provider types to friendly names and their models
        provider_info = {
            ProviderType.GOOGLE: {"name": "Google Gemini", "env_key": "GEMINI_API_KEY"},
            ProviderType.OPENAI: {"name": "OpenAI", "env_key": "OPENAI_API_KEY"},
        }

        def format_model_entry(provider, display_name: str) -> list[str]:
            try:
                capabilities = provider.get_capabilities(display_name)
            except ValueError:
                return [f"- `{display_name}` *(not recognized by provider)*"]

            canonical = capabilities.model_name
            if canonical.lower() == display_name.lower():
                header = f"- `{canonical}`"
            else:
                header = f"- `{display_name}` → `{canonical}`"

            try:
                context_value = capabilities.context_window or 0
            except AttributeError:
                context_value = 0
            try:
                context_value = int(context_value)
            except (TypeError, ValueError):
                context_value = 0

            if context_value >= 1_000_000:
                context_str = f"{context_value // 1_000_000}M context"
            elif context_value >= 1_000:
                context_str = f"{context_value // 1_000}K context"
            elif context_value > 0:
                context_str = f"{context_value} context"
            else:
                context_str = "unknown context"

            try:
                description = capabilities.description or "No description available"
            except AttributeError:
                description = "No description available"
            lines = [header, f"  - {context_str}", f"  - {description}"]
            if capabilities.allow_code_generation:
                lines.append("  - Supports structured code generation")
            return lines

        # Check each native provider type
        for provider_type, info in provider_info.items():
            # Check if provider is enabled
            provider = ModelProviderRegistry.get_provider(provider_type)
            is_configured = provider is not None

            output_lines.append(f"## {info['name']} {'✅' if is_configured else '❌'}")

            if is_configured:
                output_lines.append("**Status**: Configured and available")
                has_restrictions = bool(restriction_service and restriction_service.has_restrictions(provider_type))

                if has_restrictions:
                    restricted_names = sorted(set(restricted_models_by_provider.get(provider_type, [])))

                    if restricted_names:
                        output_lines.append("\n**Models (policy restricted)**:")
                        for model_name in restricted_names:
                            output_lines.extend(format_model_entry(provider, model_name))
                    else:
                        output_lines.append("\n*No models are currently allowed by restriction policy.*")
                else:
                    output_lines.append("\n**Models**:")

                    aliases = []
                    for model_name, capabilities in provider.get_capabilities_by_rank():
                        try:
                            description = capabilities.description or "No description available"
                        except AttributeError:
                            description = "No description available"

                        try:
                            context_window = capabilities.context_window or 0
                        except AttributeError:
                            context_window = 0

                        if context_window >= 1_000_000:
                            context_str = f"{context_window // 1_000_000}M context"
                        elif context_window >= 1_000:
                            context_str = f"{context_window // 1_000}K context"
                        else:
                            context_str = f"{context_window} context" if context_window > 0 else "unknown context"

                        output_lines.append(f"- `{model_name}` - {context_str}")
                        output_lines.append(f"  - {description}")
                        if capabilities.allow_code_generation:
                            output_lines.append("  - Supports structured code generation")

                        for alias in capabilities.aliases or []:
                            if alias != model_name:
                                aliases.append(f"- `{alias}` → `{model_name}`")

                    if aliases:
                        output_lines.append("\n**Aliases**:")
                        output_lines.extend(sorted(aliases))
            else:
                output_lines.append(f"**Status**: Not configured (set {info['env_key']})")

            output_lines.append("")


        output_lines.append("")

        # Add summary
        output_lines.append("## Summary")

        # Count configured providers
        configured_count = sum(
            [
                1
                for provider_type, info in provider_info.items()
                if ModelProviderRegistry.get_provider(provider_type) is not None
            ]
        )

        output_lines.append(f"**Configured Providers**: {configured_count}")

        # Get total available models
        try:
            from providers.registry import ModelProviderRegistry

            # Get all available models respecting restrictions
            available_models = ModelProviderRegistry.get_available_models(respect_restrictions=True)
            total_models = len(available_models)
            output_lines.append(f"**Total Available Models**: {total_models}")
        except Exception as e:
            logger.warning(f"Error getting total available models: {e}")

        # Add usage tips
        output_lines.append("\n**Usage Tips**:")
        output_lines.append("- Use model aliases (e.g., 'flash', 'gpt5') for convenience")
        output_lines.append("- Set GEMINI_API_KEY and/or OPENAI_API_KEY for full functionality")

        # Format output
        content = "\n".join(output_lines)

        tool_output = ToolOutput(
            status="success",
            content=content,
            content_type="text",
            metadata={
                "tool_name": self.name,
                "configured_providers": configured_count,
            },
        )

        return [TextContent(type="text", text=tool_output.model_dump_json())]

    def get_model_category(self) -> ToolModelCategory:
        """Return the model category for this tool."""
        return ToolModelCategory.FAST_RESPONSE  # Simple listing, no AI needed
