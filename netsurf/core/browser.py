"""Browser discovery and management for netsurf."""

import os
import platform
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Callable
import urllib.request
import urllib.error

from .config import get_config_value, set_config_value


DEFAULT_REMOTE_PORT = 9222

# User consent callback - set by CLI
_user_consent_callback: Optional[Callable[[str], bool]] = None
_user_choice_callback: Optional[Callable[[str, list[str]], int]] = None


def set_consent_callback(callback: Callable[[str], bool]) -> None:
    """Set callback for user consent prompts."""
    global _user_consent_callback
    _user_consent_callback = callback


def set_choice_callback(callback: Callable[[str, list[str]], int]) -> None:
    """Set callback for user choice prompts."""
    global _user_choice_callback
    _user_choice_callback = callback


@dataclass
class BrowserInfo:
    """Information about a discovered browser."""
    name: str
    path: Optional[str]
    version: Optional[str] = None
    is_available: bool = False


# Known browser paths by platform (Chromium-based only, no Firefox)
BROWSER_PATHS = {
    "Windows": {
        "chrome": [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
        ],
        "edge": [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ],
        "brave": [
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ],
    },
    "Darwin": {  # macOS
        "chrome": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
        "edge": ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
        "brave": ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
    },
    "Linux": {
        "chrome": ["/usr/bin/google-chrome", "/usr/bin/chromium-browser", "/usr/bin/chromium"],
        "brave": ["/usr/bin/brave-browser"],
    },
}

# Process names by browser
BROWSER_PROCESS_NAMES = {
    "Windows": {
        "chrome": ["chrome.exe"],
        "edge": ["msedge.exe"],
        "brave": ["brave.exe"],
    },
    "Darwin": {
        "chrome": ["Google Chrome"],
        "edge": ["Microsoft Edge"],
        "brave": ["Brave Browser"],
    },
    "Linux": {
        "chrome": ["chrome", "chromium", "chromium-browser"],
        "brave": ["brave"],
    },
}


def discover_browsers() -> list[BrowserInfo]:
    """Discover installed browsers on the system."""
    system = platform.system()
    browsers = []
    
    paths_by_browser = BROWSER_PATHS.get(system, {})
    
    for browser_name, possible_paths in paths_by_browser.items():
        for path in possible_paths:
            if Path(path).exists():
                browsers.append(BrowserInfo(
                    name=browser_name,
                    path=path,
                    is_available=True,
                ))
                break  # Found this browser, move to next
        else:
            # Browser not found in any path
            browsers.append(BrowserInfo(
                name=browser_name,
                path=None,
                is_available=False,
            ))
    
    return browsers


def get_available_browsers() -> list[str]:
    """Get list of available browser names."""
    browsers = discover_browsers()
    return [b.name for b in browsers if b.is_available]


def get_default_browser() -> Optional[str]:
    """Get the configured default browser."""
    return get_config_value("browser.default")


def set_default_browser(name: str) -> bool:
    """Set the default browser. Returns True if browser exists."""
    browsers = discover_browsers()
    available = [b.name for b in browsers if b.is_available]
    
    if name.lower() not in available:
        return False
    
    set_config_value("browser.default", name.lower())
    return True


def get_browser_path(name: Optional[str] = None) -> Optional[str]:
    """Get the path to a browser executable."""
    if name is None:
        name = get_default_browser()
    
    if name is None:
        # Try to find any available browser
        browsers = discover_browsers()
        for b in browsers:
            if b.is_available:
                return b.path
        return None
    
    browsers = discover_browsers()
    for browser in browsers:
        if browser.name == name.lower() and browser.is_available:
            return browser.path
    
    return None


def is_browser_running(browser_name: Optional[str] = None) -> bool:
    """Check if browser processes are running."""
    if browser_name is None:
        browser_name = get_default_browser() or "chrome"
    
    system = platform.system()
    process_names = BROWSER_PROCESS_NAMES.get(system, {}).get(browser_name.lower(), [])
    
    if system == "Windows":
        for proc_name in process_names:
            try:
                result = subprocess.run(
                    ["tasklist", "/FI", f"IMAGENAME eq {proc_name}"],
                    capture_output=True,
                    text=True,
                )
                if proc_name.lower() in result.stdout.lower():
                    return True
            except Exception:
                pass
    else:
        for proc_name in process_names:
            try:
                result = subprocess.run(
                    ["pgrep", "-f", proc_name],
                    capture_output=True,
                )
                if result.returncode == 0:
                    return True
            except Exception:
                pass
    
    return False


def kill_browser_processes(browser_name: Optional[str] = None, ask_consent: bool = True) -> dict:
    """
    Kill all processes for the specified browser.
    
    Args:
        browser_name: Browser to kill (default: configured default)
        ask_consent: If True, ask user before killing
    
    Returns:
        Dict with 'killed', 'cancelled', 'error'
    """
    if browser_name is None:
        browser_name = get_default_browser() or "chrome"
    
    # Check if browser is running
    if not is_browser_running(browser_name):
        return {"killed": 0, "cancelled": False, "message": "No browser processes running"}
    
    # Ask for consent
    if ask_consent and _user_consent_callback:
        consent = _user_consent_callback(
            f"Browser '{browser_name}' is running. Close it to start with remote debugging?"
        )
        if not consent:
            # Ask if they want to use a different browser
            available = get_available_browsers()
            other_browsers = [b for b in available if b != browser_name]
            
            if other_browsers and _user_choice_callback:
                choice = _user_choice_callback(
                    "Would you like to use a different browser?",
                    ["Cancel"] + other_browsers,
                )
                if choice > 0:
                    # User chose a different browser
                    new_browser = other_browsers[choice - 1]
                    set_default_browser(new_browser)
                    return kill_browser_processes(new_browser, ask_consent=True)
            
            return {"killed": 0, "cancelled": True, "message": "User cancelled"}
    
    system = platform.system()
    process_names = BROWSER_PROCESS_NAMES.get(system, {}).get(browser_name.lower(), [])
    
    killed = 0
    
    if system == "Windows":
        for proc_name in process_names:
            try:
                result = subprocess.run(
                    ["taskkill", "/F", "/IM", proc_name],
                    capture_output=True,
                    text=True,
                )
                if result.returncode == 0:
                    killed += 1
            except Exception:
                pass
    else:
        for proc_name in process_names:
            try:
                subprocess.run(
                    ["pkill", "-f", proc_name],
                    capture_output=True,
                )
                killed += 1
            except Exception:
                pass
    
    # Wait for processes to fully terminate
    time.sleep(1)
    
    return {"killed": killed, "cancelled": False, "message": f"Closed {browser_name}"}


def is_cdp_available(port: int = DEFAULT_REMOTE_PORT) -> bool:
    """Check if Chrome DevTools Protocol endpoint is available."""
    try:
        req = urllib.request.urlopen(
            f"http://localhost:{port}/json/version",
            timeout=2,
        )
        return req.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def start_browser_with_debugging(
    port: int = DEFAULT_REMOTE_PORT,
    browser_name: Optional[str] = None,
    ask_consent: bool = True,
) -> dict:
    """
    Start browser with remote debugging enabled.
    
    Args:
        port: Remote debugging port
        browser_name: Browser to start
        ask_consent: Ask user before closing existing browser
    
    Returns:
        Status dict with 'success', 'message', 'port', 'browser'
    """
    if browser_name is None:
        browser_name = get_default_browser()
    
    browser_path = get_browser_path(browser_name)
    
    if browser_path is None:
        available = get_available_browsers()
        if not available:
            return {
                "success": False,
                "message": "No browser found",
                "port": port,
            }
        # Use first available
        browser_name = available[0]
        browser_path = get_browser_path(browser_name)
    
    # Check if CDP is already available
    if is_cdp_available(port):
        return {
            "success": True,
            "message": f"Browser already running with debugging on port {port}",
            "port": port,
            "browser": browser_name,
            "already_running": True,
        }
    
    # Kill existing processes
    kill_result = kill_browser_processes(browser_name, ask_consent=ask_consent)
    if kill_result.get("cancelled"):
        return {
            "success": False,
            "message": "User cancelled browser launch",
            "port": port,
            "cancelled": True,
        }
    
    # Start browser with remote debugging
    try:
        args = [
            browser_path,
            f"--remote-debugging-port={port}",
            "--no-first-run",
            "--no-default-browser-check",
        ]
        
        # Start detached process
        if platform.system() == "Windows":
            subprocess.Popen(
                args,
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        
        # Wait for browser to start and CDP to be available
        for _ in range(10):
            time.sleep(0.5)
            if is_cdp_available(port):
                set_config_value("browser.remote_port", port)
                return {
                    "success": True,
                    "message": f"Browser started with debugging on port {port}",
                    "port": port,
                    "browser": browser_name,
                }
        
        return {
            "success": False,
            "message": "Browser started but CDP not available",
            "port": port,
        }
        
    except Exception as e:
        return {
            "success": False,
            "message": f"Failed to start browser: {str(e)}",
            "port": port,
        }


def ensure_browser_running(port: int = DEFAULT_REMOTE_PORT, ask_consent: bool = True) -> dict:
    """
    Ensure a browser with remote debugging is running.
    
    Asks user before closing existing browser processes.
    """
    return start_browser_with_debugging(port, ask_consent=ask_consent)


def get_cdp_endpoint(port: int = DEFAULT_REMOTE_PORT) -> str:
    """Get the Chrome DevTools Protocol endpoint URL."""
    return f"http://localhost:{port}"


def connect_to_browser(port: int) -> dict:
    """Connect to an existing browser via remote debugging port."""
    set_config_value("browser.remote_port", port)
    
    if is_cdp_available(port):
        return {
            "success": True,
            "message": f"Connected to browser at localhost:{port}",
            "port": port,
        }
    else:
        return {
            "success": False,
            "message": f"No browser found at localhost:{port}",
            "port": port,
        }


def check_browser_status() -> dict:
    """Check the status of browser availability."""
    browsers = discover_browsers()
    default = get_default_browser()
    remote_port = get_config_value("browser.remote_port") or DEFAULT_REMOTE_PORT
    
    available = [b.name for b in browsers if b.is_available]
    unavailable = [b.name for b in browsers if not b.is_available]
    
    cdp_available = is_cdp_available(remote_port)
    
    return {
        "available": available,
        "unavailable": unavailable,
        "default": default,
        "remote_port": remote_port,
        "cdp_available": cdp_available,
    }
