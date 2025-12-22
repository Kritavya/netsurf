"""Run manager for netsurf agent execution.

Orchestrates the full Plan → Act → Verify loop with user interaction.
"""

import json
from datetime import datetime
from typing import Any, Callable, Optional

from ..core.logging import end_run, log_event, start_run, get_current_run_id
from ..core.memory import store_memory
from ..core.safety import check_url_safety, check_content_for_injection, format_safety_warning
from .planner import create_plan, format_plan_for_human
from .executor import execute_plan, set_user_input_callback, set_user_confirm_callback, set_status_callback


# Global run state
_is_running: bool = False
_should_stop: bool = False


def is_running() -> bool:
    """Check if an agent run is currently in progress."""
    return _is_running


def request_stop() -> bool:
    """Request the current run to stop gracefully."""
    global _should_stop
    
    if not _is_running:
        return False
    
    _should_stop = True
    log_event("stop_requested")
    return True


def should_stop() -> bool:
    """Check if a stop has been requested."""
    return _should_stop


def run_agent(
    goal: str,
    on_status: Optional[Callable[[str], None]] = None,
    on_input: Optional[Callable[[str], str]] = None,
    on_confirm: Optional[Callable[[str], bool]] = None,
) -> dict[str, Any]:
    """
    Run the full agent loop for a goal.
    
    Executes: Plan → Act → Verify
    
    Args:
        goal: The goal to achieve.
        on_status: Callback for status updates (human-readable).
        on_input: Callback to get user input.
        on_confirm: Callback for yes/no confirmations.
    
    Returns:
        Run result summary.
    """
    global _is_running, _should_stop
    
    if _is_running:
        return {
            "status": "error",
            "error": "A run is already in progress",
        }
    
    _is_running = True
    _should_stop = False
    
    # Set up callbacks
    def _status(msg: str):
        if on_status:
            on_status(msg)
    
    def _input(prompt: str) -> str:
        if on_input:
            return on_input(prompt)
        return ""
    
    def _confirm(prompt: str) -> bool:
        if on_confirm:
            return on_confirm(prompt)
        return True
    
    # Wire callbacks to executor
    set_status_callback(_status)
    set_user_input_callback(_input)
    set_user_confirm_callback(_confirm)
    
    run_id = start_run()
    log_event("agent_started", {"goal": goal})
    
    _status(f"🎯 Goal: {goal}")
    _status(f"📋 Run ID: {run_id}")
    
    try:
        # Phase 1: Plan
        _status("\n📝 Phase 1: Planning...")
        
        if should_stop():
            raise InterruptedError("Run stopped by user")
        
        plan = create_plan(goal)
        
        # Show plan to user
        _status(format_plan_for_human(plan))
        
        # Store plan to memory
        store_memory(
            f"Created plan for: {goal}",
            memory_type="plan",
            metadata={"plan": plan, "run_id": run_id}
        )
        
        # Check for warnings
        if plan.get("warnings"):
            for warning in plan["warnings"]:
                _status(f"⚠️ {warning}")
        
        # Get user input if needed
        if plan.get("needs_user_input"):
            _status("\n📝 Some information is needed:")
            for info in plan["needs_user_input"]:
                value = _input(f"  {info}: ")
                # Store in plan for executor to use
                if "user_inputs" not in plan:
                    plan["user_inputs"] = {}
                plan["user_inputs"][info] = value
        
        # Confirm before executing
        if plan.get("status") != "stub":
            if not _confirm("\n▶️ Proceed with this plan?"):
                end_run("cancelled", "User cancelled plan")
                return {
                    "run_id": run_id,
                    "goal": goal,
                    "status": "cancelled",
                    "reason": "User cancelled plan",
                }
        
        # Phase 2: Execute
        _status("\n🚀 Phase 2: Executing...")
        
        if should_stop():
            raise InterruptedError("Run stopped by user")
        
        execution_result = execute_plan(plan)
        
        log_event("execution_complete", {
            "succeeded": execution_result.get("steps_succeeded"),
            "failed": execution_result.get("steps_failed"),
        })
        
        # Phase 3: Verify
        _status("\n✅ Phase 3: Verifying...")
        
        verification = {
            "verified": execution_result.get("steps_failed", 0) == 0,
            "steps_succeeded": execution_result.get("steps_succeeded", 0),
            "steps_failed": execution_result.get("steps_failed", 0),
        }
        
        result = {
            "run_id": run_id,
            "goal": goal,
            "status": execution_result.get("status", "completed"),
            "plan": plan,
            "execution": execution_result,
            "verification": verification,
            "completed_at": datetime.now().isoformat(),
        }
        
        # Final status
        if verification["verified"]:
            _status(f"\n🎉 Goal completed successfully!")
        else:
            failed = verification["steps_failed"]
            _status(f"\n⚠️ Completed with {failed} failed step(s)")
        
        end_run("completed")
        
        return result
        
    except InterruptedError as e:
        log_event("run_interrupted", {"reason": str(e)})
        end_run("stopped", str(e))
        _status(f"\n⏹️ Run stopped: {str(e)}")
        return {
            "run_id": run_id,
            "goal": goal,
            "status": "stopped",
            "reason": str(e),
        }
        
    except Exception as e:
        log_event("run_error", {"error": str(e)})
        end_run("error", str(e))
        _status(f"\n❌ Error: {str(e)}")
        return {
            "run_id": run_id,
            "goal": goal,
            "status": "error",
            "error": str(e),
        }
        
    finally:
        _is_running = False
        _should_stop = False
