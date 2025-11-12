from __future__ import annotations

from typing import Any, Callable

from loguru import logger
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from acce_backend.config.settings import get_settings

settings = get_settings()


class LLMError(Exception):
    """Base exception for LLM service errors."""


class RateLimitError(LLMError):
    """Raised when rate limit is exceeded."""


class APIError(LLMError):
    """Raised when API call fails."""


class LLMClient:
    def __init__(self) -> None:
        self.provider = settings.llm.provider
        self._openai_client: Any = None
        self._anthropic_client: Any = None

    def _get_openai_client(self):
        """Lazy initialization of OpenAI client."""
        if self._openai_client is None:
            try:
                from openai import OpenAI

                api_key = settings.llm.openai_api_key
                if not api_key:
                    raise LLMError("OpenAI API key not configured")
                self._openai_client = OpenAI(api_key=api_key)
            except ImportError:
                raise LLMError("OpenAI library not installed")
        return self._openai_client

    def _get_anthropic_client(self):
        """Lazy initialization of Anthropic client."""
        if self._anthropic_client is None:
            try:
                from anthropic import Anthropic

                api_key = settings.llm.anthropic_api_key
                if not api_key:
                    raise LLMError("Anthropic API key not configured")
                self._anthropic_client = Anthropic(api_key=api_key)
            except ImportError:
                raise LLMError("Anthropic library not installed")
        return self._anthropic_client

    @retry(
        retry=retry_if_exception_type((RateLimitError, APIError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=60),
    )
    def generate(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        system_prompt: str | None = None,
    ) -> str:
        """
        Generate text using the configured LLM provider.

        Args:
            prompt: The user prompt
            max_tokens: Maximum tokens to generate (defaults to config)
            temperature: Sampling temperature (defaults to config)
            system_prompt: Optional system prompt for context

        Returns:
            Generated text

        Raises:
            LLMError: If generation fails
            RateLimitError: If rate limit is exceeded
        """
        max_tokens = max_tokens or settings.llm.max_tokens_default
        temperature = temperature if temperature is not None else settings.llm.temperature_default

        logger.debug(
            "LLM generate called provider={} max_tokens={} temperature={}",
            self.provider,
            max_tokens,
            temperature,
        )

        try:
            if self.provider == "openai":
                return self._generate_openai(prompt, max_tokens, temperature, system_prompt)
            elif self.provider == "anthropic":
                return self._generate_anthropic(prompt, max_tokens, temperature, system_prompt)
            else:
                raise LLMError(f"Unknown provider: {self.provider}")
        except Exception as e:
            if "rate limit" in str(e).lower() or "429" in str(e):
                raise RateLimitError(f"Rate limit exceeded: {e}") from e
            raise APIError(f"LLM API error: {e}") from e

    def _generate_openai(
        self, prompt: str, max_tokens: int, temperature: float, system_prompt: str | None
    ) -> str:
        """Generate using OpenAI API."""
        client = self._get_openai_client()
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        response = client.chat.completions.create(
            model=settings.llm.openai_model,
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
        )

        if not response.choices or not response.choices[0].message.content:
            raise APIError("Empty response from OpenAI")

        return response.choices[0].message.content

    def _generate_anthropic(
        self, prompt: str, max_tokens: int, temperature: float, system_prompt: str | None
    ) -> str:
        """Generate using Anthropic API."""
        client = self._get_anthropic_client()

        response = client.messages.create(
            model=settings.llm.anthropic_model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt or "",
            messages=[{"role": "user", "content": prompt}],
        )

        if not response.content or not response.content[0].text:
            raise APIError("Empty response from Anthropic")

        return response.content[0].text

    def generate_json(
        self,
        prompt: str,
        *,
        max_tokens: int | None = None,
        temperature: float | None = None,
        system_prompt: str | None = None,
        schema_validator: Callable[[dict[str, Any]], None] | None = None,
    ) -> dict[str, Any]:
        """
        Generate JSON response using LLM.

        Args:
            prompt: The user prompt requesting JSON
            max_tokens: Maximum tokens to generate
            temperature: Sampling temperature
            system_prompt: Optional system prompt

        Returns:
            Parsed JSON as dictionary

        Raises:
            LLMError: If generation or parsing fails
        """
        json_prompt = f"{prompt}\n\nRespond with valid JSON only, no markdown formatting."
        response = self.generate(
            json_prompt,
            max_tokens=max_tokens,
            temperature=temperature,
            system_prompt=system_prompt,
        )

        clean_response = response.strip()

        # Try to extract JSON from markdown code blocks if present
        if "```json" in clean_response:
            start = clean_response.find("```json") + 7
            end = clean_response.find("```", start)
            clean_response = (
                clean_response[start:end].strip() if end != -1 else clean_response[start:].strip()
            )
        elif "```" in clean_response:
            start = clean_response.find("```") + 3
            end = clean_response.find("```", start)
            clean_response = (
                clean_response[start:end].strip() if end != -1 else clean_response[start:].strip()
            )

        try:
            import json

            parsed = json.loads(clean_response)
        except json.JSONDecodeError as e:
            logger.error(
                "Failed to parse JSON response: {} ... | prompt snippet: {} ...",
                clean_response[:200],
                json_prompt[:200],
            )
            raise LLMError(f"Invalid JSON response: {e}") from e

        if schema_validator is not None:
            try:
                schema_validator(parsed)
            except Exception as exc:  # pragma: no cover - validator may raise custom error
                logger.error("JSON schema validation failed: {}", exc)
                raise LLMError(f"JSON schema validation failed: {exc}") from exc

        return parsed
