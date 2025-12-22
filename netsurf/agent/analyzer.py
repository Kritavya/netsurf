"""Analyzer agent for netsurf.

The analyzer examines a URL and produces a capability map of what
can be done on the page using real browser-based DOM extraction.
"""

import json
from datetime import datetime
from typing import Any, Optional

from ..core.logging import log_event
from ..core.browser import ensure_browser_running, get_cdp_endpoint, DEFAULT_REMOTE_PORT
from ..core.safety import check_url_safety, check_content_for_injection, check_for_sensitive_fields


def analyze_url(url: str, use_existing_browser: bool = False) -> dict[str, Any]:
    """
    Analyze a URL and return a capability map.
    
    Uses Playwright to connect via CDP and extract DOM information.
    No LLM calls - pure local DOM analysis.
    
    Args:
        url: The URL to analyze.
        use_existing_browser: If True, try to use existing browser; if False, start fresh.
    
    Returns:
        A capability map as a dictionary.
    """
    log_event("analyzer_invoked", {"url": url})
    
    # Start browser with remote debugging
    if not use_existing_browser:
        browser_result = ensure_browser_running(DEFAULT_REMOTE_PORT)
        if not browser_result.get("success"):
            return {
                "url": url,
                "analyzed_at": datetime.now().isoformat(),
                "status": "error",
                "error": browser_result.get("message", "Failed to start browser"),
            }
    
    # Import playwright here to avoid startup cost
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {
            "url": url,
            "analyzed_at": datetime.now().isoformat(),
            "status": "error",
            "error": "Playwright not installed. Run: pip install playwright && playwright install chromium",
        }
    
    capability_map = {
        "url": url,
        "analyzed_at": datetime.now().isoformat(),
        "status": "success",
        "page_info": {},
        "capabilities": {
            "navigation": {
                "links": [],
                "forms": [],
                "buttons": [],
            },
            "content": {
                "text_blocks": [],
                "headings": [],
            },
            "interactions": {
                "inputs": [],
                "selects": [],
                "checkboxes": [],
            },
        },
        "is_dynamic": False,
        "actions_available": [],
    }
    
    try:
        with sync_playwright() as p:
            # Connect to existing browser via CDP
            cdp_endpoint = get_cdp_endpoint(DEFAULT_REMOTE_PORT)
            browser = p.chromium.connect_over_cdp(cdp_endpoint)
            
            # Get first context or create new one
            contexts = browser.contexts
            if contexts:
                context = contexts[0]
            else:
                context = browser.new_context()
            
            # Create new page
            page = context.new_page()
            
            try:
                # Navigate to URL
                page.goto(url, wait_until="domcontentloaded", timeout=30000)
                
                # Wait a bit for dynamic content
                page.wait_for_timeout(1000)
                
                # Extract page info
                capability_map["page_info"] = page.evaluate("""
                    () => ({
                        title: document.title || '',
                        description: document.querySelector('meta[name="description"]')?.content || '',
                        url: window.location.href,
                        domain: window.location.hostname,
                    })
                """)
                
                # Extract links (limit to 50)
                capability_map["capabilities"]["navigation"]["links"] = page.evaluate("""
                    () => {
                        const links = Array.from(document.querySelectorAll('a[href]'));
                        return links.slice(0, 50).map(a => ({
                            text: a.textContent?.trim().substring(0, 100) || '',
                            href: a.href,
                            visible: a.offsetParent !== null,
                        })).filter(l => l.text || l.href);
                    }
                """)
                
                # Extract buttons
                capability_map["capabilities"]["navigation"]["buttons"] = page.evaluate("""
                    () => {
                        const buttons = Array.from(document.querySelectorAll('button, [role="button"], input[type="submit"], input[type="button"]'));
                        return buttons.slice(0, 30).map(b => ({
                            text: b.textContent?.trim().substring(0, 100) || b.value || '',
                            type: b.type || 'button',
                            visible: b.offsetParent !== null,
                        })).filter(b => b.text);
                    }
                """)
                
                # Extract forms
                capability_map["capabilities"]["navigation"]["forms"] = page.evaluate("""
                    () => {
                        const forms = Array.from(document.querySelectorAll('form'));
                        return forms.slice(0, 10).map(f => ({
                            action: f.action || '',
                            method: f.method || 'get',
                            inputs: Array.from(f.querySelectorAll('input, select, textarea')).length,
                        }));
                    }
                """)
                
                # Extract inputs
                capability_map["capabilities"]["interactions"]["inputs"] = page.evaluate("""
                    () => {
                        const inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]):not([type="submit"]):not([type="button"]), textarea'));
                        return inputs.slice(0, 30).map(i => ({
                            name: i.name || '',
                            type: i.type || 'text',
                            placeholder: i.placeholder || '',
                            visible: i.offsetParent !== null,
                        }));
                    }
                """)
                
                # Extract selects
                capability_map["capabilities"]["interactions"]["selects"] = page.evaluate("""
                    () => {
                        const selects = Array.from(document.querySelectorAll('select'));
                        return selects.slice(0, 20).map(s => ({
                            name: s.name || '',
                            options: Array.from(s.options).slice(0, 10).map(o => o.text),
                        }));
                    }
                """)
                
                # Extract headings
                capability_map["capabilities"]["content"]["headings"] = page.evaluate("""
                    () => {
                        const headings = Array.from(document.querySelectorAll('h1, h2, h3'));
                        return headings.slice(0, 20).map(h => ({
                            level: parseInt(h.tagName[1]),
                            text: h.textContent?.trim().substring(0, 200) || '',
                        })).filter(h => h.text);
                    }
                """)
                
                # Extract main text content (limited)
                capability_map["capabilities"]["content"]["text_blocks"] = page.evaluate("""
                    () => {
                        const main = document.querySelector('main, article, [role="main"]') || document.body;
                        const text = main.innerText || '';
                        // Get first 500 characters
                        return [{ preview: text.substring(0, 500).trim() }];
                    }
                """)
                
                # Detect if page is dynamic (SPA indicators)
                capability_map["is_dynamic"] = page.evaluate("""
                    () => {
                        const hasReact = !!window.React || !!document.querySelector('[data-reactroot]');
                        const hasVue = !!window.Vue || !!document.querySelector('[data-v-]');
                        const hasAngular = !!window.ng || !!document.querySelector('[ng-app], [data-ng-app]');
                        const hasShadowDOM = document.querySelectorAll('*').length > 0 && 
                            Array.from(document.querySelectorAll('*')).some(el => el.shadowRoot);
                        return hasReact || hasVue || hasAngular || hasShadowDOM;
                    }
                """)
                
                # Build actions available based on what we found
                actions = []
                if capability_map["capabilities"]["navigation"]["links"]:
                    actions.append({
                        "action": "click_link",
                        "description": f"Click on links ({len(capability_map['capabilities']['navigation']['links'])} found)",
                    })
                if capability_map["capabilities"]["navigation"]["buttons"]:
                    actions.append({
                        "action": "click_button",
                        "description": f"Click buttons ({len(capability_map['capabilities']['navigation']['buttons'])} found)",
                    })
                if capability_map["capabilities"]["interactions"]["inputs"]:
                    actions.append({
                        "action": "type",
                        "description": f"Enter text in inputs ({len(capability_map['capabilities']['interactions']['inputs'])} found)",
                    })
                if capability_map["capabilities"]["interactions"]["selects"]:
                    actions.append({
                        "action": "select",
                        "description": f"Select from dropdowns ({len(capability_map['capabilities']['interactions']['selects'])} found)",
                    })
                actions.append({"action": "scroll", "description": "Scroll the page"})
                actions.append({"action": "extract", "description": "Extract text content"})
                
                capability_map["actions_available"] = actions
                
                if capability_map["is_dynamic"]:
                    capability_map["notes"] = "Dynamic page detected (SPA). Vision model may be needed for complex interactions."
                
            finally:
                page.close()
            
    except Exception as e:
        capability_map["status"] = "error"
        capability_map["error"] = str(e)
    
    log_event("analysis_completed", {"url": url, "status": capability_map["status"]})
    
    return capability_map


def format_capability_map_as_json(cap_map: dict[str, Any]) -> str:
    """Format a capability map as pretty-printed JSON."""
    return json.dumps(cap_map, indent=2)


def get_available_actions(cap_map: dict[str, Any]) -> list[str]:
    """Extract list of available action types from capability map."""
    actions = cap_map.get("actions_available", [])
    return [a.get("action") for a in actions if a.get("action")]
