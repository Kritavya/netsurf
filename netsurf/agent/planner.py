"""Planner agent stub for netsurf.

The planner generates a structured plan of actions to achieve a goal.
This is a stub implementation that returns mock data.
"""

import json
from datetime import datetime
from typing import Any

from ..core.logging import log_event


def create_plan(goal: str) -> dict[str, Any]:
    """
    Create a plan to achieve the given goal.
    
    This is a stub - actual implementation would use an LLM.
    
    Args:
        goal: The goal/objective to plan for.
    
    Returns:
        A structured plan as a dictionary.
    """
    log_event("planner_invoked", {"goal": goal})
    
    # Stub plan structure
    plan = {
        "goal": goal,
        "created_at": datetime.now().isoformat(),
        "status": "stub",
        "steps": [
            {
                "step_id": 1,
                "action": "navigate",
                "description": "Navigate to relevant webpage",
                "parameters": {"url": "https://example.com"},
                "status": "pending",
            },
            {
                "step_id": 2,
                "action": "extract",
                "description": "Extract relevant information",
                "parameters": {"selector": "main"},
                "status": "pending",
            },
            {
                "step_id": 3,
                "action": "verify",
                "description": "Verify goal completion",
                "parameters": {},
                "status": "pending",
            },
        ],
        "estimated_duration_seconds": 30,
        "confidence": 0.0,  # Stub has no confidence
        "reasoning": "This is a stub plan. Actual planning requires LLM integration.",
    }
    
    log_event("plan_created", {"step_count": len(plan["steps"])})
    
    return plan


def format_plan_as_json(plan: dict[str, Any]) -> str:
    """Format a plan as pretty-printed JSON."""
    return json.dumps(plan, indent=2)


def validate_plan(plan: dict[str, Any]) -> tuple[bool, str]:
    """
    Validate a plan structure.
    
    Returns:
        Tuple of (is_valid, error_message).
    """
    if not plan.get("goal"):
        return False, "Plan missing goal"
    
    if not plan.get("steps"):
        return False, "Plan has no steps"
    
    for step in plan.get("steps", []):
        if not step.get("action"):
            return False, f"Step {step.get('step_id', '?')} missing action"
    
    return True, ""
