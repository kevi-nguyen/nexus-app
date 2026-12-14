from typing import Any, Dict, Optional

from llm.orchestrator import call_llm
from llm.prompts import CHAT_SYSTEM_PROMPT
from utils.log import Log


def _build_preference_prompt_section(preferences: Dict[str, Any]) -> str:
    """Build a system prompt addendum from user preferences.

    Translates structured preferences into natural-language instructions
    that steer the LLM's response style without hard-coded branching.
    """
    lines = ["[User Preferences]"]

    verbosity = preferences.get("ai_verbosity", "medium")
    verbosity_map = {
        "low": "Keep responses concise and to the point. Avoid elaboration.",
        "medium": "Provide balanced responses with moderate detail.",
        "high": "Provide thorough, detailed responses with rich explanations.",
    }
    lines.append(f"- Verbosity: {verbosity_map.get(verbosity, verbosity_map['medium'])}")

    proposal_style = preferences.get("proposal_style", "auto")
    if proposal_style == "ask-heavy":
        lines.append("- The user prefers to be asked for confirmation before changes.")
    elif proposal_style == "suggest":
        lines.append("- The user likes suggestions but not excessive confirmation prompts.")

    return "\n".join(lines)


class ChatLLM:
    @staticmethod
    async def generate_response(
        user_input: str,
        history: list = None,
        preferences: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Generate a natural language response.

        Args:
            user_input: The current user message.
            history: Recent conversation history.
            preferences: Optional user preference dict for personalization.
        """
        Log.info(f"Chat generating response for: '{user_input}'")
        
        try:
            # format history string
            history_str = ""
            if history:
                for msg in history[-5:]: # Last 5 turns
                    role = msg.get("role", "user")
                    content = msg.get("content", "")
                    history_str += f"{role}: {content}\n"
            
            full_prompt = f"Conversation History:\n{history_str}\nUser: {user_input}\nAssistant:"

            # Build system prompt with optional preference section
            system_prompt = CHAT_SYSTEM_PROMPT
            if preferences:
                pref_section = _build_preference_prompt_section(preferences)
                system_prompt = f"{system_prompt}\n\n{pref_section}"

            response = await call_llm(
                task="chat",
                prompt=full_prompt,
                system_prompt=system_prompt,
            )
            
            # Robust extraction of string content from ChatCompletion or dict
            if hasattr(response, "choices") and len(response.choices) > 0:
                # Handle OpenAI-style response object
                return response.choices[0].message.content
            
            if isinstance(response, dict):
                # Handle cached dict or raw JSON response
                if "choices" in response and len(response["choices"]) > 0:
                    choice = response["choices"][0]
                    if "message" in choice and "content" in choice["message"]:
                        return choice["message"]["content"]
                
                # Fallback for other dict structures
                for key in ["content", "message", "response", "text"]:
                    if key in response and isinstance(response[key], str):
                        return response[key]
            
            if hasattr(response, "content") and isinstance(response.content, str):
                return response.content
                
            return str(response)

        except Exception as e:
            Log.error(f"Chat generation failed: {e}")
            return "I apologize, but I'm having trouble connecting to my thought process right now."

chat_llm = ChatLLM()

