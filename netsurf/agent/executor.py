"""Executor agent for netsurf.

The executor carries out planned actions using browser automation.
"""

import json
from datetime import datetime
from typing import Any, Optional, Callable

from ..core.logging import log_event
from ..core.browser import ensure_browser_running, get_cdp_endpoint, DEFAULT_REMOTE_PORT
from ..core.safety import is_action_safe, check_for_sensitive_fields, format_safety_warning
from ..core.memory import store_memory


# Callbacks for user interaction
_user_input_callback: Optional[Callable[[str], str]] = None
_user_confirm_callback: Optional[Callable[[str], bool]] = None
_status_callback: Optional[Callable[[str], None]] = None


def set_user_input_callback(callback: Callable[[str], str]) -> None:
    """Set callback for getting user input."""
    global _user_input_callback
    _user_input_callback = callback


def set_user_confirm_callback(callback: Callable[[str], bool]) -> None:
    """Set callback for user confirmation."""
    global _user_confirm_callback
    _user_confirm_callback = callback


def set_status_callback(callback: Callable[[str], None]) -> None:
    """Set callback for status updates."""
    global _status_callback
    _status_callback = callback


def _status(message: str) -> None:
    """Send status update."""
    if _status_callback:
        _status_callback(message)


def _ask_user(prompt: str) -> str:
    """Ask user for input."""
    if _user_input_callback:
        return _user_input_callback(prompt)
    return ""


def _confirm(prompt: str) -> bool:
    """Ask user for confirmation."""
    if _user_confirm_callback:
        return _user_confirm_callback(prompt)
    return True  # Default to yes if no callback


def execute_step(step: dict[str, Any], page: Any) -> dict[str, Any]:
    """
    Execute a single step from a plan.
    
    Args:
        step: The step to execute.
        page: Playwright page object.
    
    Returns:
        The step result.
    """
    action = step.get("action", "unknown")
    target = step.get("target", "")
    value = step.get("value", "")
    step_num = step.get("step", "?")
    description = step.get("description", action)
    
    log_event("step_executing", {"step": step_num, "action": action})
    _status(f"Step {step_num}: {description}")
    
    # Safety check
    safety = is_action_safe(action, target, value)
    if not safety.is_safe:
        warning = format_safety_warning(safety)
        _status(f"⚠️ Safety warning:\n{warning}")
        
        if not _confirm(f"Proceed with potentially unsafe action?"):
            return {
                "step": step_num,
                "action": action,
                "status": "skipped",
                "reason": "User declined unsafe action",
            }
    
    result = {
        "step": step_num,
        "action": action,
        "executed_at": datetime.now().isoformat(),
        "status": "success",
    }
    
    try:
        if action == "navigate":
            _status(f"🌐 Navigating to {target}")
            page.goto(target, wait_until="domcontentloaded", timeout=30000)
            result["url"] = page.url
            
        elif action == "click":
            _status(f"👆 Clicking: {target}")
            page.click(target, timeout=10000)
            page.wait_for_timeout(500)
            
        elif action == "type":
            # Check if we need user input
            if step.get("requires_input") or not value:
                value = _ask_user(step.get("prompt", f"Enter value for {target}:"))
            
            _status(f"⌨️ Typing in: {target}")
            page.fill(target, value)
            
        elif action == "scroll":
            direction = value or "down"
            _status(f"📜 Scrolling {direction}")
            if direction == "down":
                page.evaluate("window.scrollBy(0, 500)")
            elif direction == "up":
                page.evaluate("window.scrollBy(0, -500)")
            elif direction == "bottom":
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            elif direction == "top":
                page.evaluate("window.scrollTo(0, 0)")
                
        elif action == "extract":
            _status(f"📄 Extracting content from: {target}")
            if target:
                content = page.locator(target).text_content()
            else:
                content = page.evaluate("document.body.innerText")
            result["content"] = content[:2000] if content else ""
            
        elif action == "wait":
            wait_time = int(value) if value.isdigit() else 1000
            _status(f"⏳ Waiting {wait_time}ms")
            page.wait_for_timeout(wait_time)
            
        elif action == "ask_user":
            user_response = _ask_user(value or target)
            result["user_response"] = user_response
            
        elif action == "submit":
            _status(f"📤 Submitting form")
            if target:
                page.click(target)
            else:
                page.keyboard.press("Enter")
            page.wait_for_timeout(1000)
            
        else:
            result["status"] = "unknown_action"
            result["error"] = f"Unknown action: {action}"
            
    except Exception as e:
        result["status"] = "error"
        result["error"] = str(e)
        log_event("step_error", {"step": step_num, "error": str(e)})
    
    log_event("step_completed", {
        "step": step_num,
        "status": result["status"],
    })
    
    return result


def execute_plan(plan: dict[str, Any]) -> dict[str, Any]:
    """
    Execute a complete plan with real browser automation.
    
    Args:
        plan: The plan to execute.
    
    Returns:
        Execution summary.
    """
    steps = plan.get("steps", [])
    goal = plan.get("goal", "Unknown goal")
    
    log_event("plan_execution_started", {"goal": goal, "step_count": len(steps)})
    _status(f"🚀 Starting execution for: {goal}")
    
    # Check if user info is needed
    user_inputs = {}
    for info_needed in plan.get("needs_user_input", []):
        user_inputs[info_needed] = _ask_user(f"Please provide: {info_needed}")
    
    # Start browser
    _status("🌐 Starting browser...")
    browser_result = ensure_browser_running(ask_consent=True)
    
    if not browser_result.get("success"):
        if browser_result.get("cancelled"):
            return {
                "goal": goal,
                "status": "cancelled",
                "message": "Browser launch cancelled by user",
            }
        return {
            "goal": goal,
            "status": "error",
            "error": browser_result.get("message", "Failed to start browser"),
        }
    
    # Import playwright
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "goal": goal,
            "status": "error",
            "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }
    
    results = []
    
    try:
        with sync_playwright() as p:
            browser = p.chromium.connect_over_cdp(get_cdp_endpoint(DEFAULT_REMOTE_PORT))
            
            contexts = browser.contexts
            if contexts:
                context = contexts[0]
            else:
                context = browser.new_context()
            
            page = context.new_page()
            
            try:
                for step in steps:
                    # Replace placeholders with user inputs
                    if step.get("value"):
                        for key, val in user_inputs.items():
                            step["value"] = step["value"].replace(f"{{{key}}}", val)
                    
                    result = execute_step(step, page)
                    results.append(result)
                    
                    # Store to memory
                    store_memory(
                        f"Executed: {step.get('description', step.get('action'))}",
                        memory_type="action",
                        metadata={"step": step.get("step"), "result": result["status"]}
                    )
                    
                    if result["status"] == "error":
                        _status(f"❌ Step failed: {result.get('error')}")
                        if not _confirm("Continue despite error?"):
                            break
                
            finally:
                # Don't close page - leave for user to see
                pass
    
    except Exception as e:
        log_event("execution_error", {"error": str(e)})
        return {
            "goal": goal,
            "status": "error",
            "error": str(e),
            "results": results,
        }
    
    succeeded = sum(1 for r in results if r["status"] == "success")
    failed = sum(1 for r in results if r["status"] == "error")
    
    summary = {
        "goal": goal,
        "status": "completed" if failed == 0 else "partial",
        "started_at": datetime.now().isoformat(),
        "steps_executed": len(results),
        "steps_succeeded": succeeded,
        "steps_failed": failed,
        "results": results,
    }
    
    _status(f"✅ Execution complete: {succeeded}/{len(steps)} steps succeeded")
    
    # Store execution summary to memory
    store_memory(
        f"Completed goal: {goal} ({succeeded}/{len(steps)} steps)",
        memory_type="execution",
        metadata=summary,
    )
    
    log_event("plan_execution_completed", {
        "succeeded": succeeded,
        "failed": failed,
    })
    
    return summary


def get_page_state(page: Any) -> dict[str, Any]:
    """Get current page state for replanning."""
    try:
        return {
            "url": page.url,
            "title": page.title(),
            "inputs": page.evaluate("""
                () => Array.from(document.querySelectorAll('input:not([type="hidden"])')).slice(0, 20).map(i => ({
                    name: i.name, type: i.type, placeholder: i.placeholder
                }))
            """),
            "buttons": page.evaluate("""
                () => Array.from(document.querySelectorAll('button, input[type="submit"]')).slice(0, 10).map(b => ({
                    text: b.textContent?.trim() || b.value, type: b.type
                }))
            """),
        }
    except Exception:
        return {}
