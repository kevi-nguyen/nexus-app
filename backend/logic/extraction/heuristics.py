
import re
from typing import Optional

from models.pipeline import Mention, PerceptionResult
from logic.metadata_schema import normalize_label


class Heuristics:
    @staticmethod
    def detect_intent(text: str) -> Optional[PerceptionResult]:
        """
        Fast, deterministic intent detection.
        Returns PerceptionResult, or None if no match.
        """
        text = text.lower().strip()
        
        # 1. Progress Logging
        # "Log 2 hours on Project X", "Spent 30m on Y"
        match = re.search(r"^(log|spent|track)\s+(.+)\s+(on|for)\s+(.+)", text)
        if match:
            # group 4 is likely the entity
            entity = match.group(4).strip()
            amount = match.group(2).strip()
            return PerceptionResult(
                intent="progress",
                mentions=[
                    Mention(
                        text=entity.title(),
                        normalized=entity.title(),
                        attributes={
                            "amount": amount,
                            "description": f"Progress log for {entity.title()}",
                        },
                        is_implicit=False,
                    )
                ],
                confidence=1.0,
                reasoning="Matched explicit progress logging pattern.",
            )

        # 2. Delete Command
        # "Delete Project X", "Remove task Y"
        match = re.search(r"^(delete|remove|destroy)\s+(.+)", text)
        if match:
            entity = match.group(2).strip()
            # If "my account" or generic, maybe ignore? For now accept.
            return PerceptionResult(
                intent="delete",
                mentions=[
                    Mention(
                        text=entity.title(),
                        normalized=entity.title(),
                        attributes={},
                        is_implicit=False,
                    )
                ],
                confidence=1.0,
                reasoning="Matched explicit delete command.",
            )
            
        # 3. Create Command (Strict)
        # "Create project X", "Add habit Y", "New distortion Z"
        match = re.search(
            r"^(create|add|new)\s+(project|goal|anchor|objective|milestone|task|habit|routine|process|system|engine|pulse|event|meeting|checkin|distortion|worry|fear|blocker|archive|memory|record|note)\s+(.+)",
            text,
        )
        if match:
            raw_type = match.group(2).strip().lower()
            name = match.group(3).strip()
            
            # Map robustly to domain terms
            label = "Default"
            if raw_type in ["project", "goal", "anchor"]:
                label = "Anchor"
            elif raw_type in ["habit", "routine", "process", "engine"]:
                label = "Engine"
            elif raw_type in ["pulse", "event", "meeting"]:
                label = "Pulse"
            elif raw_type in ["distortion", "worry", "fear"]:
                label = "Distortion"
            elif raw_type in ["archive", "memory", "storage"]:
                label = "Archive"
            elif raw_type in ["note", "file"]:
                label = "Default"
            canonical = normalize_label(label)
            return PerceptionResult(
                intent="create",
                mentions=[
                    Mention(
                        text=name.title(),
                        normalized=name.title(),
                        attributes={
                            "label": canonical,
                            "description": f"{name.title()} ({canonical})",
                            "metadata": {},
                        },
                        is_implicit=False,
                    )
                ],
                confidence=1.0,
                reasoning=f"Matched explicit create command for {canonical}.",
            )

        # 3b. Guided create phrasing
        # "I would like to start a new project called X"
        match = re.search(
            r"^i\s+(?:would\s+like|want|need)\s+to\s+(?:start|create|add)\s+(?:a|an)?\s*(?:new\s+)?(project|goal|anchor|objective|milestone|habit|routine|process|system|engine|pulse|event|meeting|checkin|distortion|worry|fear|blocker|archive|memory|record|note)\s+(?:called\s+)?(.+)$",
            text,
        )
        if match:
            raw_type = match.group(1).strip().lower()
            name = match.group(2).strip()
            canonical = normalize_label(raw_type)
            return PerceptionResult(
                intent="create",
                mentions=[
                    Mention(
                        text=name.title(),
                        normalized=name.title(),
                        attributes={
                            "label": canonical,
                            "description": "",
                            "metadata": {},
                        },
                        is_implicit=False,
                    )
                ],
                confidence=0.92,
                reasoning=f"Matched guided create phrasing for {canonical}.",
            )

        # 4. Desire/Goal statements -> implicit create
        # "I want to go to bed earlier", "I'd like to run daily", "I'm trying to sleep earlier"
        match = re.search(
            r"^(?:i\s+)?(?:want|wanna|need|would\s+like|i'd\s+like|plan|aim)\s+to\s+(.+)$",
            text,
        ) or re.search(
            r"^i(?:'m| am)\s+(?:trying|working)\s+to\s+(.+)$",
            text,
        ) or re.search(
            r"^i\s+want\s+to\s+improve\s+(.+)$",
            text,
        )
        if match:
            goal_text = match.group(1).strip()
            # Truncate at sentence boundaries, subordinate clauses, and conjunctions
            # to extract a clean noun phrase for the entity name
            goal_text = re.split(
                r"\s+(?:so\s+(?:i|that)|but|because|since|when|while|if|and\s+(?:i|then)|,|\.)",
                goal_text,
                maxsplit=1,
            )[0].strip()
            # Further cap at reasonable length (8 words max)
            words = goal_text.split()
            if len(words) > 8:
                goal_text = " ".join(words[:8])
            name = goal_text.title()
            return PerceptionResult(
                intent="create",
                mentions=[
                    Mention(
                        text=name,
                        normalized=name,
                        attributes={
                            "label": "Anchor",
                            "description": f"{name} (Anchor)",
                            "metadata": {},
                        },
                        is_implicit=True,
                    )
                ],
                evidence=[goal_text],
                confidence=0.78,
                reasoning="Matched implicit goal statement.",
            )

        # 5. Merge/Link Command
        # "Merge X with Y", "Link X to Y as FUELS"
        match = re.search(
            r"^(merge|link)\s+(.+?)\s+(?:with|and|to)\s+(.+?)(?:\s+(?:as|using|type)\s+(.+))?$",
            text,
        )
        if match:
            source = match.group(2).strip()
            target = match.group(3).strip()
            rel_type = (match.group(4) or "RELATED_TO").strip().upper()
            
            common_attrs = {
                "source": source.title(),
                "target": target.title(),
                "relation_type": rel_type,
            }
            
            return PerceptionResult(
                intent="merge",
                mentions=[
                    Mention(text=source.title(), normalized=source.title(), attributes=common_attrs),
                    Mention(text=target.title(), normalized=target.title()),
                ],
                attributes=common_attrs,
                confidence=1.0,
                reasoning=f"Matched explicit merge command: {source} -> {target} [{rel_type}]",
            )

        return None
