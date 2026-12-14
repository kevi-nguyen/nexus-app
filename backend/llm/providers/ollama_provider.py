
import os
import instructor
from openai import AsyncOpenAI
from typing import Any, Optional, Type
from pydantic import BaseModel
from utils.log import Log
from llm.providers.base import LLMProvider

class OllamaProvider(LLMProvider):
    """Local Ollama provider."""
    
    def __init__(self):
        host = os.getenv("OLLAMA_HOST", "http://ollama:11434")
        self.raw_client = AsyncOpenAI(
            base_url=f"{host}/v1",
            api_key="ollama", # Required but unused by Ollama
            timeout=300.0,
        )
        self.client = instructor.from_openai(
            self.raw_client,
            mode=instructor.Mode.JSON,
        )
        self.default_model = os.getenv("LOCAL_MODEL", "llama3.2:latest")

    async def call(
        self, 
        prompt: str, 
        response_model: Optional[Type[BaseModel]] = None,
        system_prompt: str = "You are a helpful assistant.",
        **kwargs
    ) -> Any:
        model = kwargs.get("model", self.default_model)
        temperature = kwargs.get("temperature", 0.0)
        
        Log.debug(f"Ollama call: model={model}, temp={temperature}")
        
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
            Log.error(f"Ollama API error: {e}")
            raise e
