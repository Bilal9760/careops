from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from app.core.config import Settings, get_settings
from app.core.errors import ExternalServiceUnavailableError

SchemaT = TypeVar("SchemaT", bound=BaseModel)


class GeminiClient:
    """Server-side wrapper for structured Google Gemini API calls."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()
        self._client = (
            genai.Client(api_key=self._settings.GEMINI_API_KEY.strip())
            if self._settings.gemini_configured
            else None
        )

    @property
    def is_configured(self) -> bool:
        return self._client is not None

    def generate_structured(
        self,
        *,
        system_instruction: str,
        user_content: str,
        response_schema: type[SchemaT],
    ) -> SchemaT:
        if self._client is None:
            raise ExternalServiceUnavailableError(
                "Gemini API key is not configured on the backend."
            )

        try:
            response = self._client.models.generate_content(
                model=self._settings.GEMINI_MODEL,
                contents=user_content,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    temperature=0.1,
                    response_mime_type="application/json",
                    response_schema=response_schema,
                ),
            )
            if response.parsed is not None and isinstance(response.parsed, response_schema):
                return response.parsed
            if response.text:
                return response_schema.model_validate_json(response.text)
            raise ValueError("Empty structured response returned by Gemini.")
        except ExternalServiceUnavailableError:
            raise
        except Exception as exc:
            raise ExternalServiceUnavailableError(
                f"Gemini structured generation failed: {type(exc).__name__}"
            ) from exc


def get_gemini_client() -> GeminiClient:
    return GeminiClient()
