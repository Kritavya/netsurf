"""Run manager for netsurf agent execution.

Handles starting, stopping, and monitoring agent runs.
"""

import signal
import sys
import threading
from datetime import datetime
from typing import Any, Callable, Optional

from ..core.logging import end_run, log_event, start_run, get_current_run_id
from .planner import create_plan
from .executor import execute_plan


# Global run state
_is_running: bool = False
_should_stop: bool = False
_run_thread: Optional[threading.Thread] = None
_run_lock = threading.Lock()


def is_running() -> bool:
    """Check if an agent run is currently in progress."""
    return _is_running


def request_stop() -> bool:
    """
    Request the current run to stop gracefully.
    
    Returns:
        True if a run was in progress and stop was requested.
    """
    global _should_stop
    
    with _run_lock:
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
    on_progress: Optional[Callable[[str, dict[str, Any]], None]] = None,
) -> dict[str, Any]:
    """
    Run the full agent loop for a goal.
    
    This is a stub implementation of the Plan → Act → Verify loop.
    
    Args:
        goal: The goal to achieve.
        on_progress: Optional callback for progress updates.
    
    Returns:
        Run result summary.
    """
    global _is_running, _should_stop
    
    with _run_lock:
        if _is_running:
            return {
                "status": "error",
                "error": "A run is already in progress",
            }
        _is_running = True
        _should_stop = False
    
    run_id = start_run()
    log_event("agent_started", {"goal": goal})
    
    if on_progress:
        on_progress("started", {"run_id": run_id, "goal": goal})
    
    try:
        # Phase 1: Plan
        if on_progress:
            on_progress("planning", {"phase": "plan"})
        
        if should_stop():
            raise InterruptedError("Run stopped by user")
        
        plan = create_plan(goal)
        log_event("planning_complete", {"steps": len(plan.get("steps", []))})
        
        if on_progress:
            on_progress("planned", {"plan": plan})
        
        # Phase 2: Execute (Act)
        if on_progress:
            on_progress("executing", {"phase": "act"})
        
        if should_stop():
            raise InterruptedError("Run stopped by user")
        
        execution_result = execute_plan(plan)
        log_event("execution_complete", {
            "succeeded": execution_result.get("steps_succeeded"),
            "failed": execution_result.get("steps_failed"),
        })
        
        if on_progress:
            on_progress("executed", {"result": execution_result})
        
        # Phase 3: Verify (stubbed)
        if on_progress:
            on_progress("verifying", {"phase": "verify"})
        
        verification = {
            "verified": False,
            "status": "stub",
            "reason": "Verification not implemented in stub",
        }
        
        result = {
            "run_id": run_id,
            "goal": goal,
            "status": "stub_completed",
            "plan": plan,
            "execution": execution_result,
            "verification": verification,
            "completed_at": datetime.now().isoformat(),
        }
        
        end_run("completed")
        
        if on_progress:
            on_progress("completed", result)
        
        return result
        
    except InterruptedError as e:
        log_event("run_interrupted", {"reason": str(e)})
        end_run("stopped", str(e))
        return {
            "run_id": run_id,
            "goal": goal,
            "status": "stopped",
            "reason": str(e),
        }
        
    except Exception as e:
        log_event("run_error", {"error": str(e)})
        end_run("error", str(e))
        return {
            "run_id": run_id,
            "goal": goal,
            "status": "error",
            "error": str(e),
        }
        
    finally:
        with _run_lock:
            _is_running = False
            _should_stop = False


def run_agent_async(
    goal: str,
    on_progress: Optional[Callable[[str, dict[str, Any]], None]] = None,
) -> str:
    """
    Start an agent run in a background thread.
    
    Args:
        goal: The goal to achieve.
        on_progress: Optional callback for progress updates.
    
    Returns:
        The run ID.
    """
    global _run_thread
    
    run_id = start_run()
    
    def _run():
        run_agent(goal, on_progress)
    
    _run_thread = threading.Thread(target=_run, daemon=True)
    _run_thread.start()
    
    return run_id
