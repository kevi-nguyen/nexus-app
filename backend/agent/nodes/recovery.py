"""Recovery nodes: clarification, disambiguation, and suggestions."""

from typing import Any, Dict, List

from agent.agent_state import AgentState
from agent.nodes._helpers import LLMClarificationResponse, trace_event
from db.vector_index import VectorIndex
from llm.orchestrator import call_llm
from llm.prompts import CLARIFICATION_SYSTEM_PROMPT
from logic.decision_engine import decision_engine
from logic.metadata_schema import REQUIRED_METADATA_FIELDS
from models.pipeline import TurnState
from utils.log import Log


async def node_build_clarification(state: AgentState) -> Dict[str, Any]:
    """Build conversational clarification using LLM for natural questions."""
    Log.stage("R1. Build Clarification")
    certainty = state.get("certainty_check")
    extraction = state.get("extraction_result")
    intent_result = state.get("intent_result")
    link_result = state.get("link_result")
    history = state.get("chat_history") or []

    entity_name = extraction.entity_name if extraction else "this item"
    label = extraction.label if extraction else "Default"
    missing = certainty.missing_fields if certainty else (extraction.missing_fields if extraction else [])

    # ── LLM-powered conversational clarification ──
    reply = None
    fields_addressed = list(missing[:3])

    if missing:
        user_input = state.get("input_message", "")
        prompt = (
            f"Entity name: {entity_name}\n"
            f"Entity type: {label}\n"
            f"User said: \"{user_input}\"\n"
            f"Missing fields: {', '.join(missing[:3])}\n"
            f"Field definitions:\n"
        )
        field_defs = {
            "outcome": "The desired result or end state",
            "horizon": "Timeline or deadline",
            "success_metric": "How to measure progress",
            "cadence": "How often it happens",
            "trigger": "What initiates the action",
            "effort": "Time/energy per session",
            "severity": "How severe (for distortions)",
            "impact_area": "Which area of life is affected",
        }
        for f in missing[:3]:
            prompt += f"  - {f}: {field_defs.get(f, f)}\n"

        try:
            llm_response = await call_llm(
                task="clarification",
                prompt=prompt,
                response_model=LLMClarificationResponse,
                system_prompt=CLARIFICATION_SYSTEM_PROMPT,
            )
            if llm_response.question:
                reply = llm_response.question
                if llm_response.fields_addressed:
                    fields_addressed = llm_response.fields_addressed
        except Exception as exc:
            Log.warn(f"[build_clarification] LLM question generation failed: {exc}")

    # Fallback to deterministic questions
    if not reply:
        questions = decision_engine._build_clarification_questions(
            missing, label, entity_name,
            allowed_fields=list(REQUIRED_METADATA_FIELDS.get(label, ())),
            limit=3,
        )
        reply = questions[0].question if questions else "Could you share one more detail?"

    # Track turn state for follow-up detection
    existing_turn_state = state.get("turn_state")
    turn_count = (existing_turn_state.turn_count + 1) if existing_turn_state else 1

    new_turn_state = TurnState(
        pending_action="clarify_fields",
        pending_entity=entity_name,
        pending_label=label,
        pending_fields=missing[:3],
        pending_intent=intent_result.intent if intent_result else "create",
        turn_count=turn_count,
    )

    # Build structured clarification for mobile app
    questions_data = [{"field": f, "question": reply, "reason": f"required_for_{label.lower()}"} for f in fields_addressed]
    proposal = {
        "type": "clarification",
        "params": {
            "questions": questions_data,
            "missing_fields": missing,
            "entity_name": entity_name,
            "entity_label": label,
        },
    }

    clarification = {
        "questions": questions_data,
        "missing_fields": missing,
        "confidence_breakdown": certainty.confidence_breakdown if certainty else {},
        "mode": "blocking",
    }

    Log.info("[build_clarification]", entity=entity_name, label=label, missing_count=len(missing), turn_count=turn_count)

    return {
        "proposal": proposal,
        "logic_response": reply,
        "chat_response": reply,
        "clarification": clarification,
        "turn_state": new_turn_state,
        "trace_events": trace_event(state, "build_clarification", entity=entity_name, missing=missing, turn_count=turn_count),
    }


def node_build_disambiguation(state: AgentState) -> Dict[str, Any]:
    """Build rich disambiguation response with candidate details."""
    Log.stage("R2. Build Disambiguation")
    link_result = state.get("link_result")

    ambiguous_entities = []
    all_candidates = []
    if link_result:
        for entity in link_result.entities:
            if entity.status == "ambiguous":
                ambiguous_entities.append(entity.normalized)
                all_candidates.extend(entity.candidates)

    entity_name = ambiguous_entities[0] if ambiguous_entities else "this item"

    candidate_cards = []
    for c in all_candidates[:5]:
        candidate_cards.append({
            "name": c.get("name", ""),
            "label": c.get("label", "Entity"),
            "description": c.get("description", ""),
            "id": c.get("id", ""),
        })

    reply = f"I want to get this right. Which '{entity_name}' did you mean?"
    if candidate_cards:
        for i, c in enumerate(candidate_cards, 1):
            reply += f"\n  {i}. {c['name']} [{c['label']}]"
            if c.get("description"):
                reply += f" — {c['description'][:60]}"

    proposal = {
        "type": "disambiguation",
        "params": {
            "entity_name": entity_name,
            "candidates": candidate_cards,
        },
    }

    Log.info("[build_disambiguation]", entity=entity_name, candidates=len(candidate_cards))

    return {
        "proposal": proposal,
        "logic_response": reply,
        "chat_response": reply,
        "trace_events": trace_event(state, "build_disambiguation", entity=entity_name, candidates=len(candidate_cards)),
    }


async def node_build_suggestions(state: AgentState) -> Dict[str, Any]:
    """
    Recovery suggestions when entity not found.
    Queries the graph for related Distortions, Engines, and Anchors
    that could connect to the new entity.
    """
    Log.stage("R3. Build Suggestions")
    link_result = state.get("link_result")
    grounded = state.get("grounded_context")
    intent_result = state.get("intent_result")
    extraction_result = state.get("extraction_result")

    missing_name = ""
    entity_label = "Default"
    if link_result:
        for entity in link_result.entities:
            if entity.status == "new":
                missing_name = entity.normalized
                entity_label = entity.label or "Default"
                break

    if extraction_result:
        entity_label = extraction_result.label or entity_label

    # Gather similar nodes from grounded context
    similar = []
    if grounded:
        for item in grounded.items:
            similar.append({
                "name": item.name,
                "label": item.label,
                "description": item.summary,
                "id": item.node_id,
            })

    # Query graph for related entities by label type
    related_suggestions: List[Dict[str, Any]] = []
    try:
        related_candidates = await VectorIndex.search_similar_nodes(
            missing_name,
            limit=5,
            min_score=0.3,
            include_archived=False,
        )
        for c in related_candidates:
            c_label = str(c.get("label", ""))
            c_name = str(c.get("name", ""))
            if any(s["name"] == c_name for s in similar):
                continue
            if entity_label == "Anchor" and c_label in ("Engine", "Distortion"):
                relation_hint = "could fuel this" if c_label == "Engine" else "might block this"
                related_suggestions.append({
                    "name": c_name,
                    "label": c_label,
                    "description": str(c.get("description", "")),
                    "id": str(c.get("id", "")),
                    "relation_hint": relation_hint,
                })
            elif entity_label == "Engine" and c_label in ("Anchor", "Distortion"):
                relation_hint = "this could fuel" if c_label == "Anchor" else "might interfere"
                related_suggestions.append({
                    "name": c_name,
                    "label": c_label,
                    "description": str(c.get("description", "")),
                    "id": str(c.get("id", "")),
                    "relation_hint": relation_hint,
                })
            elif entity_label == "Distortion" and c_label in ("Anchor", "Engine"):
                relation_hint = "this might hinder" if c_label == "Anchor" else "this could block"
                related_suggestions.append({
                    "name": c_name,
                    "label": c_label,
                    "description": str(c.get("description", "")),
                    "id": str(c.get("id", "")),
                    "relation_hint": relation_hint,
                })
    except Exception as exc:
        Log.warn(f"[build_suggestions] Graph query for related nodes failed: {exc}")

    intent = intent_result.intent if intent_result else "unknown"

    # Build response
    reply = f"I couldn't find '{missing_name}' in your graph."
    if similar:
        reply += " Did you mean one of these?"
        for i, s in enumerate(similar[:3], 1):
            desc = s["description"].split(" - ", 1)[-1] if " - " in s["description"] else s["description"]
            reply += f"\n  {i}. {s['name']} [{s['label']}]"
            if desc:
                reply += f" — {desc[:60]}"

    if related_suggestions:
        reply += f"\n\nI also found some nodes that might connect to '{missing_name}':"
        for s in related_suggestions[:3]:
            desc = s["description"][:50] if s.get("description") else ""
            reply += f"\n  • {s['name']} [{s['label']}] — {s.get('relation_hint', '')}"
            if desc:
                reply += f" ({desc})"

    if not similar and not related_suggestions:
        reply += f" Would you like to create it as a new {entity_label}?"
    else:
        reply += f"\n\nOr would you like to create '{missing_name}' as a new {entity_label}?"

    proposal = {
        "type": "recovery_suggestions",
        "params": {
            "missing_entity": missing_name,
            "entity_label": entity_label,
            "intent": intent,
            "similar_nodes": similar[:3],
            "related_nodes": related_suggestions[:3],
        },
    }

    Log.info("[build_suggestions]", missing=missing_name, similar_count=len(similar), related_count=len(related_suggestions), intent=intent)

    return {
        "proposal": proposal,
        "logic_response": reply,
        "chat_response": reply,
        "trace_events": trace_event(state, "build_suggestions", missing=missing_name, similar=len(similar), related=len(related_suggestions)),
    }
