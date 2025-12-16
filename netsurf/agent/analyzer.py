"""Analyzer agent stub for netsurf.

The analyzer examines a URL and produces a capability map of what
can be done on the page.

This is a stub implementation that returns mock data.
"""

import json
from datetime import datetime
from typing import Any

from ..core.logging import log_event


def analyze_url(url: str) -> dict[str, Any]:
    """
    Analyze a URL and return a capability map.
    
    This is a stub - actual implementation would use browser + LLM.
    
    Args:
        url: The URL to analyze.
    
    Returns:
        A capability map as a dictionary.
    """
    log_event("analyzer_invoked", {"url": url})
    
    # Stub capability map
    capability_map = {
        "url": url,
        "analyzed_at": datetime.now().isoformat(),
        "status": "stub",
        "page_info": {
            "title": "Example Page (Stub)",
            "description": "This is a stub analysis.",
            "type": "unknown",
        },
        "capabilities": {
            "navigation": {
                "links": [],
                "forms": [],
                "buttons": [],
            },
            "content": {
                "text_blocks": [],
                "images": [],
                "tables": [],
            },
            "interactions": {
                "inputs": [],
                "selects": [],
                "checkboxes": [],
            },
        },
        "actions_available": [
            {
                "action": "click",
                "description": "Click on interactive elements",
                "selector_hint": "button, a, [role='button']",
            },
            {
                "action": "type",
                "description": "Enter text into input fields",
                "selector_hint": "input, textarea",
            },
            {
                "action": "scroll",
                "description": "Scroll the page",
                "selector_hint": None,
            },
            {
                "action": "extract",
                "description": "Extract text content",
                "selector_hint": "*",
            },
        ],
        "confidence": 0.0,  # Stub has no confidence
        "notes": "This is a stub analysis. Actual analysis requires browser automation.",
    }
    
    log_event("analysis_completed", {"url": url})
    
    return capability_map


def format_capability_map_as_json(cap_map: dict[str, Any]) -> str:
    """Format a capability map as pretty-printed JSON."""
    return json.dumps(cap_map, indent=2)


def get_available_actions(cap_map: dict[str, Any]) -> list[str]:
    """Extract list of available action types from capability map."""
    actions = cap_map.get("actions_available", [])
    return [a.get("action") for a in actions if a.get("action")]
