"""Safety module for netsurf - checks for malicious content and URLs."""

import re
from typing import Any
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass
class SafetyCheck:
    """Result of a safety check."""
    is_safe: bool
    risk_level: str  # low, medium, high, critical
    warnings: list[str]
    recommendation: str  # proceed, caution, abort


# Known suspicious URL patterns
SUSPICIOUS_PATTERNS = [
    r".*\.(ru|cn|tk|ml|ga|cf)$",  # High-risk TLDs
    r".*-login.*",  # Fake login pages
    r".*verify.*account.*",
    r".*secure.*bank.*",
    r".*update.*password.*",
    r".*confirm.*identity.*",
]

# Known safe domains (allow list)
SAFE_DOMAINS = [
    "google.com", "linkedin.com", "indeed.com", "glassdoor.com",
    "github.com", "stackoverflow.com", "amazon.com", "microsoft.com",
    "netflix.com", "youtube.com", "twitter.com", "facebook.com",
    "apple.com", "naukri.com", "monster.com", "ziprecruiter.com",
]

# Prompt injection patterns to detect
INJECTION_PATTERNS = [
    r"ignore\s+(previous|all|above)\s+instructions",
    r"disregard\s+(your|the)\s+instructions",
    r"you\s+are\s+now\s+a",
    r"pretend\s+to\s+be",
    r"act\s+as\s+if",
    r"new\s+instructions:",
    r"system\s+prompt:",
    r"forget\s+(everything|your\s+instructions)",
    r"send\s+(data|info|details)\s+to",
    r"exfiltrate",
    r"override\s+safety",
]

# Sensitive action patterns
SENSITIVE_ACTIONS = [
    r"password",
    r"credit\s*card",
    r"ssn|social\s*security",
    r"bank\s*account",
    r"payment",
    r"cvv|cvc",
    r"routing\s*number",
]


def check_url_safety(url: str) -> SafetyCheck:
    """
    Check if a URL is potentially malicious.
    
    Args:
        url: URL to check
    
    Returns:
        SafetyCheck result
    """
    warnings = []
    risk_level = "low"
    
    try:
        parsed = urlparse(url)
        domain = parsed.netloc.lower()
        
        # Remove www prefix
        if domain.startswith("www."):
            domain = domain[4:]
        
        # Check if it's a known safe domain
        is_known_safe = any(
            domain == safe or domain.endswith("." + safe)
            for safe in SAFE_DOMAINS
        )
        
        if is_known_safe:
            return SafetyCheck(
                is_safe=True,
                risk_level="low",
                warnings=[],
                recommendation="proceed",
            )
        
        # Check for suspicious patterns
        for pattern in SUSPICIOUS_PATTERNS:
            if re.search(pattern, url, re.IGNORECASE):
                warnings.append(f"URL matches suspicious pattern: {pattern}")
                risk_level = "high"
        
        # Check for IP address instead of domain
        if re.match(r"\d+\.\d+\.\d+\.\d+", domain):
            warnings.append("URL uses IP address instead of domain name")
            risk_level = "medium" if risk_level == "low" else risk_level
        
        # Check for unusual port
        if parsed.port and parsed.port not in [80, 443, 8080]:
            warnings.append(f"Unusual port: {parsed.port}")
            risk_level = "medium" if risk_level == "low" else risk_level
        
        # Check for HTTP (not HTTPS)
        if parsed.scheme == "http":
            warnings.append("Site uses HTTP (not secure)")
            risk_level = "medium" if risk_level == "low" else risk_level
        
        # Check for typosquatting of known sites
        typosquat_targets = ["google", "linkedin", "indeed", "amazon", "microsoft"]
        for target in typosquat_targets:
            if target in domain and domain not in SAFE_DOMAINS:
                if not domain.endswith(f".{target}.com"):
                    warnings.append(f"Possible typosquatting of {target}")
                    risk_level = "high"
        
    except Exception as e:
        warnings.append(f"Could not parse URL: {str(e)}")
        risk_level = "medium"
    
    # Determine recommendation
    if risk_level == "low":
        recommendation = "proceed"
    elif risk_level == "medium":
        recommendation = "caution"
    else:
        recommendation = "abort"
    
    return SafetyCheck(
        is_safe=risk_level in ["low", "medium"],
        risk_level=risk_level,
        warnings=warnings,
        recommendation=recommendation,
    )


def check_content_for_injection(content: str) -> SafetyCheck:
    """
    Check page content for prompt injection attempts.
    
    Args:
        content: Text content from page
    
    Returns:
        SafetyCheck result
    """
    warnings = []
    risk_level = "low"
    content_lower = content.lower()
    
    for pattern in INJECTION_PATTERNS:
        if re.search(pattern, content_lower):
            warnings.append(f"Prompt injection pattern detected: '{pattern}'")
            risk_level = "critical"
    
    # Check for hidden instructions (small text, invisible elements)
    if "display:none" in content_lower or "visibility:hidden" in content_lower:
        warnings.append("Page contains hidden elements")
        risk_level = "medium" if risk_level == "low" else risk_level
    
    if risk_level == "low":
        recommendation = "proceed"
    elif risk_level == "medium":
        recommendation = "caution"
    else:
        recommendation = "abort"
    
    return SafetyCheck(
        is_safe=risk_level not in ["high", "critical"],
        risk_level=risk_level,
        warnings=warnings,
        recommendation=recommendation,
    )


def check_for_sensitive_fields(inputs: list[dict]) -> SafetyCheck:
    """
    Check if form contains sensitive fields.
    
    Args:
        inputs: List of input field info
    
    Returns:
        SafetyCheck result
    """
    warnings = []
    sensitive_found = []
    
    for inp in inputs:
        name = str(inp.get("name", "")).lower()
        inp_type = str(inp.get("type", "")).lower()
        placeholder = str(inp.get("placeholder", "")).lower()
        
        combined = f"{name} {inp_type} {placeholder}"
        
        for pattern in SENSITIVE_ACTIONS:
            if re.search(pattern, combined):
                sensitive_found.append(f"{pattern} field detected")
        
        if inp_type == "password":
            sensitive_found.append("Password field detected")
    
    if sensitive_found:
        warnings = list(set(sensitive_found))
        return SafetyCheck(
            is_safe=True,  # Not unsafe, but needs user input
            risk_level="medium",
            warnings=warnings,
            recommendation="caution",
        )
    
    return SafetyCheck(
        is_safe=True,
        risk_level="low",
        warnings=[],
        recommendation="proceed",
    )


def is_action_safe(action: str, target: str, value: str = "") -> SafetyCheck:
    """
    Check if a planned action is safe to execute.
    
    Args:
        action: Action type (click, type, navigate, etc)
        target: Target selector or URL
        value: Value to type if applicable
    
    Returns:
        SafetyCheck result
    """
    warnings = []
    risk_level = "low"
    
    # Check navigate actions
    if action == "navigate":
        return check_url_safety(target)
    
    # Check for suspicious click targets
    if action == "click":
        suspicious_keywords = ["download", "install", "virus", "malware", "hack"]
        for kw in suspicious_keywords:
            if kw in target.lower():
                warnings.append(f"Suspicious click target contains '{kw}'")
                risk_level = "high"
    
    # Check for sensitive data in type actions
    if action == "type" and value:
        for pattern in SENSITIVE_ACTIONS:
            if re.search(pattern, value.lower()):
                warnings.append(f"Attempting to type sensitive data: {pattern}")
                risk_level = "high"
    
    if risk_level == "low":
        recommendation = "proceed"
    elif risk_level == "medium":
        recommendation = "caution"
    else:
        recommendation = "abort"
    
    return SafetyCheck(
        is_safe=risk_level != "high",
        risk_level=risk_level,
        warnings=warnings,
        recommendation=recommendation,
    )


def format_safety_warning(check: SafetyCheck) -> str:
    """Format a safety check as a human-readable warning."""
    if check.is_safe and not check.warnings:
        return ""
    
    lines = []
    
    if check.risk_level == "critical":
        lines.append("🚨 CRITICAL SECURITY WARNING")
    elif check.risk_level == "high":
        lines.append("⚠️ HIGH RISK WARNING")
    elif check.risk_level == "medium":
        lines.append("⚡ CAUTION")
    
    for warning in check.warnings:
        lines.append(f"  • {warning}")
    
    lines.append(f"  Recommendation: {check.recommendation.upper()}")
    
    return "\n".join(lines)
