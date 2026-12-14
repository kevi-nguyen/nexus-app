"""Pipeline node: link_entities — 3-phase entity linking."""

from typing import Any, Dict, List

from agent.agent_state import AgentState
from agent.nodes._helpers import (
    LLMLinkResponse,
    recover_recent_actionable_subject,
    trace_event,
)
from llm.orchestrator import call_llm
from llm.prompts import LINK_SYSTEM_PROMPT
from logic.metadata_schema import normalize_label
from logic.resolution.entity_resolver import entity_resolver
from models.pipeline import LinkedEntity, LinkResult
from utils.log import Log


async def node_link_entities(state: AgentState) -> Dict[str, Any]:
    """3-phase entity linking: exact → fuzzy → LLM."""
    Log.stage("4. Link Entities")
    user_input = state["input_message"]
    intent_result = state.get("intent_result")
    grounded = state.get("grounded_context")
    perception = state.get("perception_result")
    history = state.get("chat_history") or []

    intent = intent_result.intent if intent_result else "none"
    if intent in ("none", "query"):
        Log.info("[link_entities] skipped for non-actionable intent")
        return {
            "link_result": LinkResult(),
            "trace_events": trace_event(state, "link_entities", skipped="non_actionable"),
        }

    entities: List[LinkedEntity] = []
    has_ambiguity = False
    has_new = False

    # Build label lookup from heuristic/perception mentions
    mention_label_lookup: Dict[str, str] = {}
    mention_attr_lookup: Dict[str, Dict[str, Any]] = {}
    mention_implicit_lookup: Dict[str, bool] = {}
    if perception and perception.mentions:
        for m in perception.mentions:
            attr_label = (m.attributes or {}).get("label", "")
            if attr_label:
                mention_label_lookup[m.normalized] = normalize_label(attr_label)
            mention_attr_lookup[m.normalized] = dict(m.attributes or {})
            mention_implicit_lookup[m.normalized] = m.is_implicit

    # Phase 1: Use heuristic mentions if available
    mention_names: List[str] = []
    if perception and perception.mentions:
        mention_names = [m.normalized for m in perception.mentions]
    else:
        # LLM extraction
        if grounded and grounded.items:
            context_text = "\n".join(f"- {item.summary}" for item in grounded.items)
        else:
            context_text = "- None"

        prompt = (
            f"Intent: {intent}\n"
            f"Existing nodes:\n{context_text}\n\n"
            f"User message: {user_input}\n"
            "Extract entity mentions."
        )
        try:
            llm_response = await call_llm(
                task="specialist",
                prompt=prompt,
                response_model=LLMLinkResponse,
                system_prompt=LINK_SYSTEM_PROMPT,
            )
            for m in llm_response.mentions:
                mention_names.append(m.normalized)
                resolved_label = normalize_label(m.label)
                mention_label_lookup[m.normalized] = resolved_label
                entities.append(LinkedEntity(
                    text=m.text,
                    normalized=m.normalized,
                    label=resolved_label,
                    is_implicit=not m.is_new,
                    link_method="llm",
                ))
        except Exception as exc:
            Log.warn(f"[link_entities] LLM extraction failed: {exc}")

    if not mention_names and state.get("is_followup"):
        recovered_name, recovered_label, _ = recover_recent_actionable_subject(history)
        if recovered_name:
            mention_names.append(recovered_name)
            if recovered_label:
                mention_label_lookup[recovered_name] = normalize_label(recovered_label)
            mention_implicit_lookup[recovered_name] = True
            Log.info("[link_entities] recovered mention from follow-up history", mention=recovered_name)

    if not mention_names and intent_result and intent_result.grounding_match:
        recovered_name = intent_result.grounding_match
        mention_names.append(recovered_name)
        if grounded:
            label = grounded.name_to_label.get(recovered_name) or grounded.name_to_label.get(recovered_name.lower())
            if label:
                mention_label_lookup[recovered_name] = normalize_label(label)
        mention_implicit_lookup[recovered_name] = True
        Log.info("[link_entities] using grounding_match as mention", mention=recovered_name)

    # Phase 2: Resolve mentions against graph
    if mention_names:
        remaining: List[str] = []
        linked_entities: List[LinkedEntity] = []

        for name in mention_names:
            name_lower = name.lower()
            if grounded and (name in grounded.name_to_id or name_lower in grounded.name_to_id):
                node_id = grounded.name_to_id.get(name, grounded.name_to_id.get(name_lower, ""))
                label = grounded.name_to_label.get(name, grounded.name_to_label.get(name_lower, "Default"))
                node_data = None
                for item in grounded.items:
                    if item.node_id == node_id:
                        node_data = {"id": item.node_id, "name": item.name, "label": item.label,
                                     "description": item.summary}
                        break
                linked_entities.append(LinkedEntity(
                    text=name, normalized=name, status="linked",
                    node_id=node_id, node=node_data, label=label,
                    link_confidence=1.0, link_method="exact",
                ))
                Log.info(f"[link_entities] exact context match: '{name}' → {node_id}")
            else:
                remaining.append(name)

        if remaining:
            resolution_results = await entity_resolver.resolve_entities(
                remaining,
                include_archived=bool(grounded.include_archived if grounded else False),
            )
            for name in remaining:
                res = resolution_results.get(name, {})
                status = res.get("status", "not_found")
                if status == "resolved":
                    node = res.get("node", {})
                    linked_entities.append(LinkedEntity(
                        text=name, normalized=name, status="linked",
                        node_id=str(node.get("id", "")), node=node,
                        label=str(node.get("label", "Default")),
                        link_confidence=0.9,
                        link_method="fuzzy" if not res.get("exact") else "exact",
                    ))
                elif status == "ambiguous":
                    has_ambiguity = True
                    linked_entities.append(LinkedEntity(
                        text=name, normalized=name, status="ambiguous",
                        candidates=res.get("candidates", []),
                        link_confidence=0.3, link_method="vector",
                    ))
                else:
                    has_new = True
                    pre_label = mention_label_lookup.get(name)
                    if not pre_label:
                        for e in entities:
                            if e.normalized == name:
                                pre_label = e.label
                                break
                    linked_entities.append(LinkedEntity(
                        text=name, normalized=name, status="new",
                        label=pre_label or "Default",
                        link_confidence=0.0, link_method="none",
                        is_implicit=mention_implicit_lookup.get(name, False),
                        attributes=mention_attr_lookup.get(name, {}),
                    ))

        entities = linked_entities

    # Carry forward perception mention attributes
    if perception and perception.mentions:
        for entity in entities:
            for mention in perception.mentions:
                if mention.normalized == entity.normalized and mention.attributes:
                    entity.attributes = dict(mention.attributes)
                    entity.is_implicit = mention.is_implicit

    link_result = LinkResult(
        entities=entities,
        has_ambiguity=has_ambiguity,
        has_new_entities=has_new,
    )

    # Build resolution_results for downstream compat
    resolution_compat: Dict[str, Any] = {}
    for e in entities:
        resolution_compat[e.normalized] = {
            "status": "resolved" if e.status == "linked" else e.status,
            "node": e.node,
            "candidates": e.candidates,
            "type_compatible": None,
        }

    Log.info(
        "[link_entities]",
        entities=len(entities),
        linked=sum(1 for e in entities if e.status == "linked"),
        ambiguous=sum(1 for e in entities if e.status == "ambiguous"),
        new=sum(1 for e in entities if e.status == "new"),
    )

    return {
        "link_result": link_result,
        "resolution_results": resolution_compat,
        "trace_events": trace_event(
            state, "link_entities",
            entities=len(entities),
            has_ambiguity=has_ambiguity,
            has_new=has_new,
        ),
    }
