from __future__ import annotations

from typing import Any, Dict, List, Tuple

from models.pipeline import EntityType, RelationType


REQUIRED_METADATA_FIELDS: Dict[str, Tuple[str, ...]] = {
    EntityType.ANCHOR.value: ("outcome", "horizon", "success_metric"),
    EntityType.ENGINE.value: ("cadence", "trigger", "effort"),
    EntityType.PULSE.value: ("cadence", "next_at", "effect", "target_node_ids"),
    EntityType.DISTORTION.value: ("severity", "impact_area", "hinders_node_ids"),
    EntityType.ARCHIVE.value: ("archive_reason", "archived_at"),
}


def normalize_label(label: str | None) -> str:
    if not label:
        return EntityType.DEFAULT.value
    raw = str(label).strip().lower()
    mapping = {
        "anchor": EntityType.ANCHOR.value,
        "goal": EntityType.ANCHOR.value,
        "project": EntityType.ANCHOR.value,
        "objective": EntityType.ANCHOR.value,
        "milestone": EntityType.ANCHOR.value,
        "engine": EntityType.ENGINE.value,
        "habit": EntityType.ENGINE.value,
        "routine": EntityType.ENGINE.value,
        "process": EntityType.ENGINE.value,
        "system": EntityType.ENGINE.value,
        "pulse": EntityType.PULSE.value,
        "event": EntityType.PULSE.value,
        "meeting": EntityType.PULSE.value,
        "checkin": EntityType.PULSE.value,
        "distortion": EntityType.DISTORTION.value,
        "worry": EntityType.DISTORTION.value,
        "fear": EntityType.DISTORTION.value,
        "blocker": EntityType.DISTORTION.value,
        "archive": EntityType.ARCHIVE.value,
        "memory": EntityType.ARCHIVE.value,
        "record": EntityType.ARCHIVE.value,
        "default": EntityType.DEFAULT.value,
    }
    return mapping.get(raw, EntityType.DEFAULT.value)


def _as_metadata_dict(attributes: Dict[str, Any]) -> Dict[str, Any]:
    raw_meta = attributes.get("metadata")
    if isinstance(raw_meta, dict):
        return dict(raw_meta)
    return {}


def build_short_description(name: str, label: str, description: str | None, metadata: Dict[str, Any] | None = None) -> str:
    base = (description or "").strip()
    if not base:
        # Try to construct a better description from metadata
        meta = metadata or {}
        if label == "Anchor" and meta.get("outcome"):
            base = f"Goal: {meta['outcome']}"
        elif label == "Engine" and meta.get("trigger"):
            base = f"Routine triggered by {meta['trigger']}"
        elif label == "Distortion" and meta.get("impact_area"):
            base = f"Distortion affecting {meta['impact_area']}"
        else:
            base = f"{name} ({label})"
    
    if len(base) > 120:
        return base[:117].rstrip() + "..."
    return base


def normalize_relationship_mentions(raw_items: Any) -> List[Dict[str, Any]]:
    normalized: List[Dict[str, Any]] = []
    if not isinstance(raw_items, list):
        return normalized

    for item in raw_items:
        if not isinstance(item, dict):
            continue
        source = str(item.get("source") or "").strip()
        target = str(item.get("target") or "").strip()
        relation_type = str(item.get("relation_type") or "FUELS").strip().upper()
        if not source or not target:
            continue
        if relation_type not in {r.value for r in RelationType}:
            relation_type = RelationType.FUELS.value

        normalized.append(
            {
                "source": source,
                "target": target,
                "relation_type": relation_type,
                "confidence": float(item.get("confidence") or 0.0),
                "reasoning": str(item.get("reasoning") or "").strip(),
                "metadata": item.get("metadata") if isinstance(item.get("metadata"), dict) else {},
            }
        )

    return normalized


def normalize_node_payload(
    *,
    label: str,
    name: str,
    attributes: Dict[str, Any],
) -> Dict[str, Any]:
    canonical_label = normalize_label(label)
    attributes = dict(attributes or {})

    metadata = _as_metadata_dict(attributes)

    reserved = {
        "label",
        "name",
        "description",
        "metadata",
        "relationship_mentions",
        "missing_required_fields",
        "confidence_breakdown",
        "next_suggestions",
    }

    extra: Dict[str, Any] = {}
    for key, value in attributes.items():
        if key in reserved:
            continue
        if key in REQUIRED_METADATA_FIELDS.get(canonical_label, ()):
            metadata.setdefault(key, value)
            continue
        extra[key] = value

    if extra:
        existing_extra = metadata.get("extra") if isinstance(metadata.get("extra"), dict) else {}
        metadata["extra"] = {**existing_extra, **extra}

    required_fields = REQUIRED_METADATA_FIELDS.get(canonical_label, ())
    missing_fields = [k for k in required_fields if metadata.get(k) in (None, "", [], {})]

    description = build_short_description(name, canonical_label, attributes.get("description"), metadata)

    return {
        "label": canonical_label,
        "name": name,
        "description": description,
        "metadata": metadata,
        "missing_required_fields": missing_fields,
    }
