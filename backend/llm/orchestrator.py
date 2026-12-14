
import time
from typing import Any, Optional, Type
from pydantic import BaseModel

from config import settings
from utils.log import Log
from llm.cache import cache
from llm.providers.groq_provider import GroqProvider
from llm.providers.ollama_provider import OllamaProvider

# Initialize providers
groq_provider = GroqProvider()
ollama_provider = OllamaProvider()

# Configuration — use centralized settings, not os.getenv
LLM_DEBUG = settings.LLM_DEBUG

def _get_provider_for_task(task: str):
    """
    Route task to the appropriate provider.
    
    Rules:
    - chat/respond -> Groq
    - extract/classify/update -> Ollama (fallback to Groq)
    - analyze/planner -> Groq
    """
    if task in ("chat", "respond", "analyze", "planner"):
        return groq_provider, None # Primary, Secondary
    elif task in ("extract", "classify", "update", "router", "specialist", "type_fallback"):
        # Temporarily using Groq for extraction as primary due to Ollama latency
        return groq_provider, ollama_provider
    else:
        # Default to Groq for unknown tasks
        return groq_provider, None

async def call_llm(
    task: str,
    prompt: str,
    response_model: Optional[Type[BaseModel]] = None,
    system_prompt: str = "You are a helpful assistant.",
    **kwargs
) -> Any:
    """
    Central entry point for all LLM calls.
    
    Features:
    - Routing based on task
    - Fallback support
    - Caching
    - Logging
    """
    
    # 1. Check Cache
    Log.debug(f"Checking cache for task '{task}'...")
    cached_response = cache.get(task, prompt, **kwargs)
    if cached_response:
        if LLM_DEBUG:
            Log.info(f"[LLM-CACHE] Hit for task: {task}")
        else:
            Log.debug(f"Cache HIT for task '{task}'")
        
        # If response_model is provided, we need to reconstruct the object
        if response_model and isinstance(cached_response, dict):
            try:
                return response_model(**cached_response)
            except Exception as e:
                Log.warn(f"Cache deserialization failed: {e}. Re-running LLM.")
        else:
            return cached_response

    Log.debug(f"Cache MISS for task '{task}'. Proceeding to LLM.")

    # 2. Select Provider
    primary, secondary = _get_provider_for_task(task)
    Log.info(f"Selected provider for '{task}': {primary.__class__.__name__} (Fallback: {secondary.__class__.__name__ if secondary else 'None'})")
    
    if LLM_DEBUG:
        Log.info(f"[LLM-START] Task: {task} | Provider: {primary.__class__.__name__} | PromptLen: {len(prompt)}")

    start_time = time.time()
    response = None
    used_provider = primary
    
    # 3. Execute with Fallback
    try:
        Log.debug(f"Calling primary provider {primary.__class__.__name__}...")
        response = await primary.call(prompt, response_model, system_prompt, **kwargs)
        Log.debug(f"Primary provider {primary.__class__.__name__} successful.")
    except Exception as e:
        Log.warn(f"Primary provider {primary.__class__.__name__} failed: {e}")
        if secondary:
            Log.info(f"Falling back to {secondary.__class__.__name__}...")
            used_provider = secondary
            try:
                response = await secondary.call(prompt, response_model, system_prompt, **kwargs)
                Log.debug(f"Fallback provider {secondary.__class__.__name__} successful.")
            except Exception as e2:
                Log.error(f"Fallback provider failed: {e2}")
                raise e2
        else:
            # Re-raise if no fallback
            Log.error(f"No fallback available for task '{task}'. Failing.")
            raise e

    duration = time.time() - start_time
    
    if LLM_DEBUG:
        resp_len = 0
        if hasattr(response, "message"):
             resp_len = len(str(response.message))
        elif isinstance(response, BaseModel):
             resp_len = len(str(response))
        else:
             resp_len = len(str(response))
             
        Log.info(f"[LLM-END] Task: {task} | Provider: {used_provider.__class__.__name__} | Time: {duration:.2f}s | RespLen: {resp_len}")
    else:
        Log.info(f"LLM Call Finished: {task} ({duration:.2f}s)")

    # 4. Cache Response
    # Only cache if successful
    if response:
        Log.debug(f"Caching response for task '{task}'")
        cache.set(task, prompt, response, **kwargs)
        
    return response

# Exposed for explicit usage/testing
def clear_llm_cache():
    cache.clear()
