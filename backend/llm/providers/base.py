
from abc import ABC, abstractmethod
from typing import Any, Optional, Type
from pydantic import BaseModel

class LLMProvider(ABC):
    """Abstract base class for LLM providers."""
    
    @abstractmethod
    async def call(
        self, 
        prompt: str, 
        response_model: Optional[Type[BaseModel]] = None,
        system_prompt: str = "You are a helpful assistant.",
        **kwargs
    ) -> Any:
        """
        Call the LLM provider.
        
        Args:
            prompt: User prompt.
            response_model: Optional Pydantic model for structured output.
            system_prompt: System instruction.
            **kwargs: Additional arguments (model, temperature, etc.)
            
        Returns:
            The response string or structured object.
        """
        pass
