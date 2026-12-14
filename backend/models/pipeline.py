from enum import Enum
from typing import Any, Dict, List, Literal, Optional, Set

from pydantic import BaseModel, Field


class EntityType(str, Enum):
    ANCHOR = "Anchor"
    ENGINE = "Engine"
    PULSE = "Pulse"
    DISTORTION = "Distortion"
    ARCHIVE = "Archive"
    DEFAULT = "Default"


class ProposalMode(str, Enum):
    AUTO = "AUTO"
    SUGGEST = "SUGGEST"
    ASK = "ASK"
    IGNORE = "IGNORE"


class PrimedContextItem(BaseModel):
    node_id: str
    name: str
    label: str
    score: float
    summary: str


class Mention(BaseModel):
    text: str
    normalized: str
    attributes: Dict[str, Any] = Field(default_factory=dict)
    is_implicit: bool = False


class RelationType(str, Enum):
    FUELS = "FUELS"
    BLOCKS = "BLOCKS"
    BOOSTS = "BOOSTS"
    HINDERS = "HINDERS"
    ARCHIVES = "ARCHIVES"
    RELATED_TO = "RELATED_TO"


class RelationshipMention(BaseModel):
    source: str
    target: str
    relation_type: RelationType
    confidence: float = 0.0
    reasoning: str = ""
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ClarificationQuestion(BaseModel):
    field: str
    question: str
    reason: str = ""
    options: List[str] = Field(default_factory=list)


class PerceptionResult(BaseModel):
    intent: Literal["create", "update", "delete", "progress", "query", "merge", "none"]
    mentions: List[Mention] = Field(default_factory=list)
    relationship_mentions: List[RelationshipMention] = Field(default_factory=list)
    missing_required_fields: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    confidence: float = 0.0
    reasoning: str = ""
    attributes: Dict[str, Any] = Field(default_factory=dict)


class TypedMention(BaseModel):
    mention: Mention
    entity_type: EntityType
    source: Literal["deterministic", "llm_fallback"]


class ResolutionItem(BaseModel):
    status: Literal["resolved", "ambiguous", "not_found"]
    node: Optional[Dict[str, Any]] = None
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    type_compatible: Optional[bool] = None


class PolicyInput(BaseModel):
    confidence: float
    is_implicit: bool
    ambiguity: bool
    history_signal: float
    conflict: bool
    risk: Literal["low", "medium", "high"]


class PolicyDecision(BaseModel):
    mode: ProposalMode
    reasons: List[str] = Field(default_factory=list)
    thresholds: Dict[str, float] = Field(default_factory=dict)
    feature_snapshot: Dict[str, Any] = Field(default_factory=dict)


class ActionDecisionV2(BaseModel):
    action: Literal[
        "ignore",
        "clarify",
        "clarify_fields",
        "propose_create",
        "propose_update",
        "propose_delete",
        "propose_progress",
        "propose_merge",
        "chat",
    ]
    reason: str
    reply_message: str = ""
    target_node: Optional[Dict[str, Any]] = None
    ambiguous_candidates: List[Dict[str, Any]] = Field(default_factory=list)
    clarification_questions: List[ClarificationQuestion] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    confidence_breakdown: Dict[str, float] = Field(default_factory=dict)
    reason_codes: List[str] = Field(default_factory=list)
    thresholds: Dict[str, float] = Field(default_factory=dict)
    feature_snapshot: Dict[str, Any] = Field(default_factory=dict)
    next_suggestions: Dict[str, Any] = Field(default_factory=dict)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    policy_mode: ProposalMode


# ─────────────────────────────────────────────────────────────────────
# V3 Grounded Pipeline Models
# ─────────────────────────────────────────────────────────────────────


class GroundedContextItem(BaseModel):
    """Single node from graph context with richer metadata."""
    node_id: str
    name: str
    label: str
    score: float
    summary: str
    metadata: Dict[str, Any] = Field(default_factory=dict)
    voltage: Optional[float] = None


class GroundedContext(BaseModel):
    """Structured graph context for downstream pipeline nodes."""
    items: List[GroundedContextItem] = Field(default_factory=list)
    existing_names: Set[str] = Field(default_factory=set)
    name_to_id: Dict[str, str] = Field(default_factory=dict)
    name_to_label: Dict[str, str] = Field(default_factory=dict)
    label_distribution: Dict[str, int] = Field(default_factory=dict)
    context_confidence: float = 0.0
    include_archived: bool = False


class IntentResult(BaseModel):
    """Focused intent classification output."""
    intent: Literal["create", "update", "delete", "progress", "merge", "query", "none"]
    confidence: float = 0.0
    reasoning: str = ""
    source: Literal["heuristic", "llm", "fallback", "turn_state"] = "llm"
    grounding_match: Optional[str] = None


class LinkedEntity(BaseModel):
    """A single entity, linked or unlinked to the graph."""
    text: str
    normalized: str
    status: Literal["linked", "ambiguous", "new"] = "new"
    node_id: Optional[str] = None
    node: Optional[Dict[str, Any]] = None
    label: Optional[str] = None
    candidates: List[Dict[str, Any]] = Field(default_factory=list)
    link_confidence: float = 0.0
    link_method: Literal["exact", "fuzzy", "vector", "llm", "none"] = "none"
    is_implicit: bool = False
    attributes: Dict[str, Any] = Field(default_factory=dict)


class LinkResult(BaseModel):
    """Output of entity linking step."""
    entities: List[LinkedEntity] = Field(default_factory=list)
    relationship_mentions: List[Dict[str, Any]] = Field(default_factory=list)
    has_ambiguity: bool = False
    has_new_entities: bool = False


class ExtractionResult(BaseModel):
    """Attributes extracted from user message."""
    entity_name: str = ""
    label: str = ""
    attributes: Dict[str, Any] = Field(default_factory=dict)
    metadata: Dict[str, Any] = Field(default_factory=dict)
    description: str = ""
    missing_fields: List[str] = Field(default_factory=list)
    evidence: List[str] = Field(default_factory=list)
    extraction_confidence: float = 0.0
    source: Literal["llm", "regex", "merged"] = "llm"


class RecoveryAction(str, Enum):
    READY = "ready"
    CLARIFY_FIELDS = "clarify_fields"
    DISAMBIGUATE = "disambiguate"
    SUGGEST_ALTERNATIVES = "suggest_alternatives"


class CertaintyCheck(BaseModel):
    """Output of certainty/completeness check."""
    is_ready: bool = False
    recovery_action: RecoveryAction = RecoveryAction.READY
    confidence_breakdown: Dict[str, float] = Field(default_factory=dict)
    missing_fields: List[str] = Field(default_factory=list)
    reasons: List[str] = Field(default_factory=list)


class TurnState(BaseModel):
    """Tracks conversation state across turns for reliable follow-up detection."""
    pending_action: Optional[str] = None
    pending_entity: Optional[str] = None
    pending_label: Optional[str] = None
    pending_fields: List[str] = Field(default_factory=list)
    pending_intent: Optional[str] = None
    turn_count: int = 0
    max_turns: int = 3

