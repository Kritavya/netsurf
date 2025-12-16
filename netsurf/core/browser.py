"""Browser discovery and management for netsurf."""

import os
import platform
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .config import get_config_value, set_config_value


@dataclass
class BrowserInfo:
    """Information about a discovered browser."""
    name: str
    path: Optional[str]
    version: Optional[str] = None
    is_available: bool = False


# Known browser paths by platform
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
        "firefox": [
            r"C:\Program Files\Mozilla Firefox\firefox.exe",
            r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
        ],
        "brave": [
            r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
            os.path.expandvars(r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe"),
        ],
    },
    "Darwin": {  # macOS
        "chrome": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"],
        "edge": ["/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"],
        "firefox": ["/Applications/Firefox.app/Contents/MacOS/firefox"],
        "safari": ["/Applications/Safari.app/Contents/MacOS/Safari"],
        "brave": ["/Applications/Brave Browser.app/Contents/MacOS/Brave Browser"],
    },
    "Linux": {
        "chrome": ["/usr/bin/google-chrome", "/usr/bin/chromium-browser", "/usr/bin/chromium"],
        "firefox": ["/usr/bin/firefox"],
        "brave": ["/usr/bin/brave-browser"],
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
        return None
    
    browsers = discover_browsers()
    for browser in browsers:
        if browser.name == name.lower() and browser.is_available:
            return browser.path
    
    return None


def connect_to_browser(port: int) -> dict:
    """
    Connect to an existing browser via remote debugging port.
    
    This is a stub - actual implementation would use CDP.
    """
    # Stub: Return connection info
    set_config_value("browser.remote_port", port)
    
    return {
        "status": "stub",
        "message": f"Would connect to browser at localhost:{port}",
        "port": port,
    }


def check_browser_status() -> dict:
    """Check the status of browser availability."""
    browsers = discover_browsers()
    default = get_default_browser()
    remote_port = get_config_value("browser.remote_port")
    
    available = [b.name for b in browsers if b.is_available]
    unavailable = [b.name for b in browsers if not b.is_available]
    
    return {
        "available": available,
        "unavailable": unavailable,
        "default": default,
        "remote_port": remote_port,
    }
