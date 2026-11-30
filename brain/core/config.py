"""Environment-driven settings for the Scientific Brain. Secrets are represented as ``SecretStr`` and are populated only from the environment (prefix ``BRAIN_``). No secret value appears in source, tests or logs. The default posture is offline-only."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from .contracts import PrivacyLevel


class BrainSettings(BaseSettings):
    """Validated settings; secrets are read from the environment only."""

    model_config = SettingsConfigDict(env_prefix="BRAIN_", extra="ignore")

    environment: Literal["offline", "production"] = "offline"
    default_privacy: PrivacyLevel = PrivacyLevel.INTERNAL
    offline_only: bool = True
    allow_hosted_for_sensitive: bool = False
    max_question_length: int = 2000
    max_top_k: int = 20
    tool_timeout_seconds: float = 5.0
    max_response_chars: int = 4000
    echo_seed: str = "cortexx-echo-v1"
    min_evidence_score: float = 0.1
    openai_api_key: SecretStr | None = None
    anthropic_api_key: SecretStr | None = None

    def has_key(self, env_var: str) -> bool:
        """Check key presence without revealing the value."""
        import os

        val = os.environ.get(env_var)
        return val is not None and len(val) > 0

    def hosted_allowed_for(self, privacy: PrivacyLevel) -> bool:
        """Return whether a hosted adapter may be used at this privacy level.
        
        Note: Hosted-provider privacy routing is explicitly DEFERRED in M1. 
        This method currently returns False when offline_only=True, and grants access
        only for PUBLIC privacy level when offline_only=False. 
        Hosted provider integration (e.g., OpenAI, Anthropic) is not implemented 
        in this release and will be addressed in a future M2 release.
        """
        if self.offline_only is True:
            return False
        if privacy is PrivacyLevel.PUBLIC:
            return True
        if privacy is PrivacyLevel.INTERNAL:
            return True
        if privacy is PrivacyLevel.SENSITIVE:
            return False
        if privacy is PrivacyLevel.RESTRICTED:
            return False
        if self.allow_hosted_for_sensitive is True and privacy is PrivacyLevel.SENSITIVE:
            return True
        return False


@lru_cache(maxsize=1)
def get_settings() -> BrainSettings:
    """Process-wide cached settings instance."""
    return BrainSettings()
