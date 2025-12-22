"""Planner agent for netsurf.

The planner generates a structured plan of actions to achieve a goal.
Uses LLM for intelligent planning.
"""

import json
from datetime import datetime
from typing import Any, Optional

from ..core.logging import log_event
from ..core.llm import generate_plan, LLMResponse
from ..core.safety import check_url_safety, format_safety_warning


def create_plan(goal: str, page_context: Optional[dict] = None) -> dict[str, Any]:
    """
    Create a plan to achieve the given goal.
    
    Uses LLM for intelligent planning when available.
    
    Args:
        goal: The goal/objective to plan for.
        page_context: Optional current page info
    
    Returns:
        A structured plan as a dictionary.
    """
    log_event("planner_invoked", {"goal": goal})
    
    # Try LLM-based planning
    llm_response = generate_plan(goal, page_context)
    
    if llm_response.success:
        try:
            plan = json.loads(llm_response.content)
            plan["created_at"] = datetime.now().isoformat()
            plan["status"] = "ready"
            plan["llm_model"] = llm_response.model
            plan["tokens_used"] = llm_response.tokens_used
            
            # Add safety checks for each step
            if "steps" in plan:
                for step in plan["steps"]:
                    if step.get("action") == "navigate":
                        safety = check_url_safety(step.get("target", ""))
                        step["safety"] = {
                            "is_safe": safety.is_safe,
                            "risk_level": safety.risk_level,
                            "warnings": safety.warnings,
                        }
            
            log_event("plan_created", {
                "step_count": len(plan.get("steps", [])),
                "model": llm_response.model,
            })
            
            return plan
            
        except json.JSONDecodeError:
            # LLM returned non-JSON, fall back to stub
            log_event("plan_parse_error", {"content": llm_response.content[:200]})
    else:
        log_event("plan_llm_error", {"error": llm_response.error})
    
    # Fallback stub plan
    plan = {
        "goal": goal,
        "created_at": datetime.now().isoformat(),
        "status": "stub",
        "steps": [
            {
                "step": 1,
                "action": "navigate",
                "target": "https://www.google.com",
                "description": "Navigate to Google to search",
            },
            {
                "step": 2,
                "action": "type",
                "target": "input[name='q']",
                "value": goal,
                "description": f"Search for: {goal}",
            },
            {
                "step": 3,
                "action": "click",
                "target": "input[type='submit']",
                "description": "Submit search",
            },
        ],
        "needs_user_input": [],
        "warnings": ["Using fallback plan - LLM not available"],
        "llm_error": llm_response.error if not llm_response.success else None,
    }
    
    log_event("plan_created_fallback", {"step_count": len(plan["steps"])})
    
    return plan


def format_plan_as_json(plan: dict[str, Any]) -> str:
    """Format a plan as pretty-printed JSON."""
    return json.dumps(plan, indent=2)


def format_plan_for_human(plan: dict[str, Any]) -> str:
    """Format a plan as human-readable text."""
    lines = []
    lines.append(f"📋 Plan for: {plan.get('goal', 'Unknown')}")
    lines.append(f"   Status: {plan.get('status', 'unknown')}")
    
    if plan.get("llm_model"):
        lines.append(f"   Model: {plan['llm_model']}")
    
    if plan.get("warnings"):
        lines.append("\n⚠️ Warnings:")
        for w in plan["warnings"]:
            lines.append(f"   • {w}")
    
    if plan.get("needs_user_input"):
        lines.append("\n📝 Information needed from you:")
        for info in plan["needs_user_input"]:
            lines.append(f"   • {info}")
    
    lines.append("\n📌 Steps:")
    for step in plan.get("steps", []):
        step_num = step.get("step", "?")
        action = step.get("action", "?")
        desc = step.get("description", "")
        
        lines.append(f"   {step_num}. [{action}] {desc}")
        
        if step.get("safety", {}).get("warnings"):
            for w in step["safety"]["warnings"]:
                lines.append(f"      ⚠️ {w}")
    
    return "\n".join(lines)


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
            return False, f"Step {step.get('step', '?')} missing action"
    
    return True, ""


def get_next_step(plan: dict[str, Any], current_step: int = 0) -> Optional[dict]:
    """Get the next step to execute."""
    steps = plan.get("steps", [])
    if current_step < len(steps):
        return steps[current_step]
    return None
