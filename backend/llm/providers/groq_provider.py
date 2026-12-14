
import os
import instructor
from openai import AsyncOpenAI
from typing import Any, Optional, Type
from pydantic import BaseModel
from utils.log import Log
from llm.providers.base import LLMProvider

class GroqProvider(LLMProvider):
    """Groq API provider."""
    
    def __init__(self):
        api_key = os.getenv("GROQ_API_KEY")
        if not api_key or api_key == "MISSING_KEY":
            Log.warn("GROQ_API_KEY is missing. Groq calls will fail.")
            
        self.raw_client = AsyncOpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=api_key or "missing",
            timeout=60.0,
        )
        self.client = instructor.from_openai(
            self.raw_client,
            mode=instructor.Mode.JSON,
        )
        self.default_model = os.getenv("GROQ_MODEL", "llama3-70b-8192")

    async def call(
        self, 
        prompt: str, 
        response_model: Optional[Type[BaseModel]] = None,
        system_prompt: str = "You are a helpful assistant.",
        **kwargs
    ) -> Any:
        model = kwargs.get("model", self.default_model)
        temperature = kwargs.get("temperature", 0.0)
        
        Log.debug(f"Groq call: model={model}, temp={temperature}")
        
        try:
            if response_model:
                return await self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    response_model=response_model,
                    temperature=temperature,
                )
            else:
                return await self.raw_client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=temperature,
                )
        except Exception as e:
            Log.error(f"Groq API error: {e}")
            raise e
