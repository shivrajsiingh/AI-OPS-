"""Base integration adapter interface with standardized health and error handling."""

from abc import ABC, abstractmethod
from typing import Any


class BaseIntegrationAdapter(ABC):
    provider: str
    display_name: str

    @abstractmethod
    async def test_connection(self, config: dict[str, Any]) -> dict[str, Any]:
        """Test connectivity and return {connected, status, message, details}."""
        raise NotImplementedError
