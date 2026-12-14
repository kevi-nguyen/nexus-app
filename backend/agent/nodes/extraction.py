"""Pipeline node: extract_attributes — narrow attribute extraction."""

from typing import Any, Dict

from agent.agent_state import AgentState
from agent.nodes._helpers import (
    LLMAttributeResponse,
    extract_attr_from_history,
    trace_event,
)
from llm.orchestrator import call_llm
from llm.prompts import ATTRIBUTE_SYSTEM_PROMPT
from logic.metadata_schema import REQUIRED_METADATA_FIELDS, normalize_label
from models.pipeline import ExtractionResult
from utils.log import Log


async def node_extract_attributes(state: AgentState) -> Dict[str, Any]:
    """Narrow attribute extraction — only factual attributes stated by user."""
    Log.stage("5. Extract Attributes")
    user_input = state["input_message"]
    intent_result = state.get("intent_result")
    link_result = state.get("link_result")
    history = state.get("chat_history") or []

    intent = intent_result.intent if intent_result else "none"
    if intent in ("none", "query") or not link_result or not link_result.entities:
        Log.info("[extract_attributes] skipped — no entities to extract for")
        return {
            "extraction_result": ExtractionResult(),
            "trace_events": trace_event(state, "extract_attributes", skipped="no_entities"),
        }

    primary = link_result.entities[0]
    entity_name = primary.normalized
    label = normalize_label(primary.label or primary.attributes.get("label", "Default"))

    # FIX: use local variable only — do NOT mutate the shared LinkedEntity object
    if intent == "create" and label == "Default":
        label = "Anchor"

    target_fields = list(REQUIRED_METADATA_FIELDS.get(label, ()))

    # Regex extraction first (cheap)
    regex_attrs: Dict[str, str] = {}
    if primary.attributes:
        meta = primary.attributes.get("metadata")
        if isinstance(meta, dict):
            regex_attrs.update(meta)
        for k, v in primary.attributes.items():
            if k in target_fields and v:
                regex_attrs[k] = str(v)

    # History regex fallback
    history_attrs = extract_attr_from_history(history + [{"role": "user", "content": user_input}])
    for key, value in history_attrs.items():
        if key in target_fields:
            regex_attrs.setdefault(key, value)

    # LLM extraction for remaining fields
    extracted_attrs = dict(regex_attrs)
    still_missing = [f for f in target_fields if f not in extracted_attrs or not extracted_attrs[f]]

    if still_missing and intent in ("create", "update"):
        try:
            prompt = (
                f"Entity: {entity_name} (type: {label})\n"
                f"Target fields to extract: {', '.join(still_missing)}\n"
                f"User message: {user_input}\n"
            )
            if history:
                history_text = "\n".join(
                    f"- {msg.get('role', 'user')}: {msg.get('content', '')}"
                    for msg in history[-6:]
                )
                prompt += f"Recent conversation:\n{history_text}\n"
            prompt += "Extract attribute values."

            llm_response = await call_llm(
                task="extract",
                prompt=prompt,
                response_model=LLMAttributeResponse,
                system_prompt=ATTRIBUTE_SYSTEM_PROMPT,
            )
            for field_name, value in llm_response.attributes.items():
                if field_name in target_fields and value:
                    extracted_attrs[field_name] = value

            description = llm_response.description or primary.attributes.get("description", "")
            source = "merged" if regex_attrs else "llm"
        except Exception as exc:
            Log.warn(f"[extract_attributes] LLM extraction failed: {exc}")
            description = primary.attributes.get("description", "")
            source = "regex"
    else:
        description = primary.attributes.get("description", "")
        source = "regex"

    final_missing = [f for f in target_fields if f not in extracted_attrs or not extracted_attrs[f]]

    extraction_result = ExtractionResult(
        entity_name=entity_name,
        label=label,
        attributes={**primary.attributes, "label": label, "metadata": extracted_attrs},
        metadata=extracted_attrs,
        description=description or f"{entity_name} ({label})",
        missing_fields=final_missing,
        evidence=[],
        extraction_confidence=1.0 - (len(final_missing) / max(len(target_fields), 1)),
        source=source,
    )

    Log.info(
        "[extract_attributes]",
        entity=entity_name,
        label=label,
        extracted=len(extracted_attrs),
        missing=len(final_missing),
        source=source,
    )

    return {
        "extraction_result": extraction_result,
        "trace_events": trace_event(
            state, "extract_attributes",
            entity=entity_name,
            label=label,
            extracted=len(extracted_attrs),
            missing=len(final_missing),
        ),
    }
