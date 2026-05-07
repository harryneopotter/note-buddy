from fastapi import APIRouter, HTTPException
from typing import Optional
from src.models.schemas import (
    DecisionRequest,
    ExtractedAction,
    JobActionsResponse,
    DecisionLogEntry,
    RuleEntry,
    ActionsExecutorResponse,
)
from src.models.database import (
    get_actions_for_job,
    get_action,
    update_action_decision,
    create_decision_log,
    create_rule,
    get_rules,
    delete_rule,
)
from src.config import PRIMARY_USER

router = APIRouter(prefix="/api/v1/actions", tags=["actions"])


@router.get("/{job_id}", response_model=JobActionsResponse)
def get_job_actions(job_id: str):
    """Get all extracted actions for a job."""
    actions = get_actions_for_job(job_id)
    return JobActionsResponse(
        job_id=job_id,
        actions=[ExtractedAction(**a) for a in actions],
    )


@router.post("/{action_id}/decide")
def decide_action(action_id: str, body: DecisionRequest):
    """Submit a decision for an action."""
    action = get_action(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action not found")
    if action["job_id"] != body.job_id:
        raise HTTPException(status_code=400, detail="Action does not belong to this job")

    decision = body.decision.value
    rule_created = False
    rule_pattern = None

    if decision in ("always_approved", "always_denied"):
        pattern = f"{action['type']}: {action['assignee']}: {action['description'][:50]}"
        rule = create_rule(
            pattern=pattern,
            decision=decision,
            action_type=action["type"],
            assignee=action["assignee"],
        )
        rule_created = True
        rule_pattern = rule["pattern"]

    update_action_decision(action_id, decision, decided_by=PRIMARY_USER)

    create_decision_log(
        action_id=action_id,
        job_id=body.job_id,
        decision=decision,
        rule_created=rule_created,
        rule_pattern=rule_pattern,
    )

    return {"success": True, "decision": decision, "rule_created": rule_created}


@router.get("/{job_id}/decisions", response_model=list[DecisionLogEntry])
def get_job_decisions(job_id: str):
    """Get all decisions for a job."""
    from src.models.database import get_decisions_for_job
    logs = get_decisions_for_job(job_id)
    return [DecisionLogEntry(**log) for log in logs]


@router.get("/rules/", response_model=list[RuleEntry])
def list_rules():
    """List all user rules."""
    rules = get_rules()
    return [RuleEntry(**r) for r in rules]


@router.delete("/rules/{rule_id}")
def remove_rule(rule_id: str):
    """Delete a rule."""
    deleted = delete_rule(rule_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Rule not found")
    return {"success": True}


@router.post("/execute-preview", response_model=ActionsExecutorResponse)
def execute_preview(body: DecisionRequest):
    """
    Mock execute all APPROVED actions for a job.
    In POC this only logs what would happen — no real execution.
    """
    import logging
    logger = logging.getLogger("ctae.actions")
    job_id = body.job_id

    actions = get_actions_for_job(job_id)
    approved = [a for a in actions if a["status"] == "approved"]

    if not approved:
        return ActionsExecutorResponse(success=True, message="No approved actions to execute", mock=True)

    executed = []
    for action in approved:
        logger.info(f"[MOCK] Would execute: {action['type']} - {action['description']}")
        executed.append(action["id"])

    return ActionsExecutorResponse(
        success=True,
        message=f"Mock executed {len(executed)} action(s)",
        mock=True,
        external_ids=executed,
    )
