import time
from typing import List

from config import settings
from db.vector_index import VectorIndex
from models.pipeline import GroundedContext, GroundedContextItem
from utils.log import Log


class GroundedContextBuilder:
    """
    Context builder — produces structured GroundedContext
    with name indexes, label distribution, and richer metadata.
    """

    @staticmethod
    def _summarize(candidate: dict) -> str:
        name = (candidate.get("name") or "").strip()
        label = (candidate.get("label") or "Entity").strip()
        description = (candidate.get("description") or "").strip()
        if description:
            return f"{name} [{label}] - {description[:100]}"
        return f"{name} [{label}]"

    async def build(
        self,
        text: str,
        k: int = 5,
        include_archived: bool = False,
    ) -> GroundedContext:
        top_k = max(1, k or settings.CONTEXT_PRIMING_TOPK)
        Log.info(f"[ground] start top_k={top_k} query_len={len(text)}")
        start = time.monotonic()

        try:
            candidates = await VectorIndex.search_similar_nodes(
                text,
                limit=top_k,
                min_score=settings.VECTOR_SEARCH_MIN_SCORE,
                include_archived=include_archived,
            )
        except Exception as exc:
            Log.warn(f"[ground] vector search failed: {exc}")
            return GroundedContext(include_archived=include_archived)

        items: List[GroundedContextItem] = []
        existing_names: set[str] = set()
        name_to_id: dict[str, str] = {}
        name_to_label: dict[str, str] = {}
        label_counts: dict[str, int] = {}

        for c in candidates[:top_k]:
            name = str(c.get("name") or "").strip()
            label = str(c.get("label") or "Entity").strip()
            node_id = str(c.get("id") or "")

            item = GroundedContextItem(
                node_id=node_id,
                name=name,
                label=label,
                score=float(c.get("score") or 0.0),
                summary=self._summarize(c),
                metadata=c.get("metadata") if isinstance(c.get("metadata"), dict) else {},
                voltage=float(c["voltage"]) if c.get("voltage") is not None else None,
            )
            items.append(item)

            if name:
                existing_names.add(name)
                existing_names.add(name.lower())
                name_to_id[name] = node_id
                name_to_id[name.lower()] = node_id
                name_to_label[name] = label
                name_to_label[name.lower()] = label
                label_counts[label] = label_counts.get(label, 0) + 1

        latency_ms = int((time.monotonic() - start) * 1000)
        max_score = max((i.score for i in items), default=0.0)

        Log.info(
            f"[ground] end latency_ms={latency_ms} "
            f"candidates={len(candidates)} returned={len(items)} "
            f"max_score={max_score:.3f}"
        )
        for idx, item in enumerate(items, start=1):
            Log.info(
                f"[ground] hit {idx} id={item.node_id} "
                f"label={item.label} score={item.score:.3f} "
                f"name={item.name}"
            )

        return GroundedContext(
            items=items,
            existing_names=existing_names,
            name_to_id=name_to_id,
            name_to_label=name_to_label,
            label_distribution=label_counts,
            context_confidence=max_score,
            include_archived=include_archived,
        )


# Singleton
grounded_context_builder = GroundedContextBuilder()
