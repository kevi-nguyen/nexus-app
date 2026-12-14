from typing import TypedDict, Optional, List, Dict, Any
from models.pipeline import (
    ActionDecisionV2,
    CertaintyCheck,
    ExtractionResult,
    GroundedContext,
    IntentResult,
    LinkResult,
    PerceptionResult,
    PolicyDecision,
    TurnState,
    TypedMention,
)

class AgentState(TypedDict):
    """
    Shared state for the LangGraph pipeline.
    """
    # ─── Input ───
    input_message: str
    chat_history: List[Dict[str, str]]

    # ─── Grounding ───
    grounded_context: Optional[GroundedContext]
    include_archived: Optional[bool]

    # ─── Intent & Entity Classification ───
    intent_result: Optional[IntentResult]
    is_actionable: Optional[bool]
    is_followup: Optional[bool]

    # ─── Entity Linking ───
    link_result: Optional[LinkResult]
    resolution_results: Optional[Dict[str, Any]]

    # ─── Attribute Extraction ───
    extraction_result: Optional[ExtractionResult]

    # ─── Certainty & Recovery ───
    certainty_check: Optional[CertaintyCheck]
    turn_state: Optional[TurnState]

    # ─── Decision & Proposal ───
    perception_result: Optional[PerceptionResult]
    typed_mentions: Optional[List[TypedMention]]
    policy_decision: Optional[PolicyDecision]
    decision_v2: Optional[ActionDecisionV2]
    proposal: Optional[Dict[str, Any]]
    clarification: Optional[Dict[str, Any]]

    # ─── Output ───
    chat_response: Optional[str]
    logic_response: Optional[str]

    # ─── Tracing & User Context ───
    trace_events: Optional[List[Dict[str, Any]]]
    user_id: Optional[str]
    user_preferences: Optional[Dict[str, Any]]
    personalization_hints: Optional[Dict[str, str]]
    request_id: Optional[str]
    turn_id: Optional[str]
