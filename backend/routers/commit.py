"""Commit endpoints — backward-compatible proposal submission."""
from fastapi import APIRouter
from pydantic import BaseModel
from typing import Dict, Any

from logic.action_executor import action_executor

router = APIRouter(prefix="/commit", tags=["commit"])


class ProposalCommitRequest(BaseModel):
    proposal: Dict[str, Any]
    approved: bool


@router.post("")
async def commit_direct_endpoint(proposal: Dict[str, Any]):
    """Alias for manual creation/legacy format — routes through ActionExecutor."""
    return await action_executor.submit_proposal(proposal)


@router.post("/proposal")
async def commit_proposal_endpoint(req: ProposalCommitRequest):
    if not req.approved:
        return {"success": False, "message": "Proposal rejected by user."}
    return await action_executor.submit_proposal(req.proposal)


@router.post("/update")
@router.post("/delete")
@router.post("/progress")
async def commit_legacy_specific_endpoint(data: Dict[str, Any]):
    """Backward compatibility for mobile-specific commit endpoints."""
    return await action_executor.submit_proposal(data)
