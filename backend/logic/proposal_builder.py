from __future__ import annotations

from typing import Dict, Any, Optional, List
import uuid

from logic.metadata_schema import normalize_label, normalize_relationship_mentions
from models.pipeline import ActionDecisionV2


class ProposalBuilder:
    @staticmethod
    def _model_to_dict(model: Any) -> Dict[str, Any]:
        if hasattr(model, "model_dump"):
            return model.model_dump()
        if hasattr(model, "dict"):
            return model.dict()
        return dict(model)

    @staticmethod
    def _confidence_level(confidence: float) -> str:
        if confidence > 0.8:
            return "high"
        if confidence > 0.5:
            return "medium"
        return "low"

    @staticmethod
    def _build_edges(attrs: Dict[str, Any], node_id: str) -> List[Dict[str, Any]]:
        edges: List[Dict[str, Any]] = []
        for rel in normalize_relationship_mentions(attrs.get("relationship_mentions")):
            source = rel["source"]
            target = rel["target"]
            relation_type = rel["relation_type"]

            if source.lower() == (attrs.get("name") or "").lower():
                source = node_id
            if target.lower() == (attrs.get("name") or "").lower():
                target = node_id

            edges.append(
                {
                    "id": str(uuid.uuid4()),
                    "source": source,
                    "target": target,
                    "type": relation_type,
                    "metadata": rel.get("metadata", {}),
                }
            )
        return edges

    @staticmethod
    def _quality_description(name: str, label: str, description: str, metadata: Dict[str, Any]) -> str:
        raw = str(description or "").strip()
        if not raw or raw.lower() in {name.lower(), f"{name.lower()} ({label.lower()})"}:
            templates = {
                "Anchor": f"A strategic outcome focused on {name.lower()} with a defined horizon and success metric.",
                "Engine": f"A repeatable system supporting {name.lower()} with clear cadence and trigger.",
                "Pulse": f"A recurring signal for {name.lower()} to track momentum and next actions.",
                "Distortion": f"A friction pattern affecting {name.lower()} that needs mitigation.",
                "Archive": f"A retained historical record for {name.lower()} and related context.",
                "Default": f"A structured node representing {name.lower()} and its core context.",
            }
            raw = templates.get(label, templates["Default"])

        if len(raw) < 24:
            raw = f"{raw.rstrip('.')} with clear purpose and measurable context."

        if len(raw) > 120:
            return raw[:117].rstrip() + "..."
        return raw

    @staticmethod
    def _decision_meta(decision: ActionDecisionV2) -> Dict[str, Any]:
        return {
            "reason_codes": decision.reason_codes or [],
            "thresholds": decision.thresholds or {},
            "feature_snapshot": decision.feature_snapshot or {},
            "confidence_breakdown": decision.confidence_breakdown or {},
        }

    @staticmethod
    def build_proposal(decision: ActionDecisionV2, confidence: float = 1.0) -> Dict[str, Any]:
        """
        Convert ActionDecisionV2 into proposal JSON matching mobile schema.
        """
        action = decision.action
        reasoning = decision.reason
        message = decision.reply_message or "Nexus has a suggestion for you."

        if action == "propose_create":
            attrs = dict(decision.attributes or {})
            node_id = str(uuid.uuid4())
            node_name = attrs.get("name", "New Node")
            label = normalize_label(attrs.get("label") or attrs.get("type", "Entity"))
            metadata = attrs.get("metadata") if isinstance(attrs.get("metadata"), dict) else {}
            description = ProposalBuilder._quality_description(
                node_name,
                label,
                str(attrs.get("description") or ""),
                metadata,
            )
            return {
                "confidence": ProposalBuilder._confidence_level(confidence),
                "new_nodes": [
                    {
                        "id": node_id,
                        "label": label,
                        "name": node_name,
                        "description": description,
                        "properties": attrs,
                        "metadata": metadata,
                        "update_message": message,
                    }
                ],
                "new_edges": ProposalBuilder._build_edges(attrs, node_id),
                "updates": [],
                "deletions": [],
                "progress": [],
                "confidence_breakdown": decision.confidence_breakdown,
                "decision_meta": ProposalBuilder._decision_meta(decision),
                "next_suggestions": decision.next_suggestions,
                "reasoning": reasoning,
                "type": "create_node",
            }

        if action == "propose_update":
            target = decision.target_node or {}
            return {
                "target_node_id": target.get("id"),
                "target_node_name": target.get("name"),
                "new_name": decision.attributes.get("name"),
                "new_description": decision.attributes.get("description"),
                "new_label": normalize_label(decision.attributes.get("label")),
                "metadata_updates": decision.attributes,
                "confidence_breakdown": decision.confidence_breakdown,
                "decision_meta": ProposalBuilder._decision_meta(decision),
                "reasoning": reasoning,
                "message": message,
                "type": "update_node",
            }

        if action == "propose_delete":
            target = decision.target_node or {}
            return {
                "target_node_id": target.get("id"),
                "target_node_name": target.get("name"),
                "confidence_breakdown": decision.confidence_breakdown,
                "decision_meta": ProposalBuilder._decision_meta(decision),
                "reasoning": reasoning,
                "message": message,
                "type": "delete_node",
            }

        if action == "propose_progress":
            target = decision.target_node or {}
            return {
                "target_node_id": target.get("id"),
                "target_node_name": target.get("name"),
                "progress_message": decision.attributes.get("status") or message,
                "metadata": decision.attributes,
                "confidence_breakdown": decision.confidence_breakdown,
                "decision_meta": ProposalBuilder._decision_meta(decision),
                "reasoning": reasoning,
                "message": message,
                "type": "progress_proposal",
            }

        if action == "propose_merge":
            attrs = dict(decision.attributes or {})
            metadata = attrs.get("metadata") if isinstance(attrs.get("metadata"), dict) else {}
            source = attrs.get("source") or attrs.get("name")
            target = attrs.get("target")
            relation_type = str(attrs.get("relation_type") or "RELATED_TO").upper()
            return {
                "source": source,
                "target": target,
                "relation_type": relation_type,
                "metadata": metadata,
                "confidence_breakdown": decision.confidence_breakdown,
                "decision_meta": ProposalBuilder._decision_meta(decision),
                "reasoning": reasoning,
                "message": message,
                "type": "merge_nodes",
            }

        if action in ("clarify", "clarify_fields"):
            params = {
                "candidates": decision.ambiguous_candidates,
                "message": message,
            }
            if action == "clarify_fields":
                params["questions"] = [ProposalBuilder._model_to_dict(q) for q in decision.clarification_questions]
                params["missing_fields"] = decision.missing_fields
                params["confidence_breakdown"] = decision.confidence_breakdown
                params["next_suggestions"] = decision.next_suggestions
                params["decision_meta"] = ProposalBuilder._decision_meta(decision)

            return {
                "type": "clarification",
                "params": params,
                "reasoning": reasoning,
            }

        return {}


proposal_builder = ProposalBuilder()
