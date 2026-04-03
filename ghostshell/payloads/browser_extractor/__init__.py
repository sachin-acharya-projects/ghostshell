import platform
from typing import Dict, List

from .base import BaseBrowserExtractor
from .linux import LinuxBrowserExtractor
from .windows import WindowsBrowserExtractor

__all__ = ["BrowserPasswordExtractor"]


class BrowserPasswordExtractor:
    """
    Unified entrypoint Factory dynamically instantiating the robust Browser
    extractor depending on the executing platform infrastructure.
    """

    def extract_all(self) -> Dict[str, List[Dict[str, str]]]:
        extractor: BaseBrowserExtractor

        if platform.system() == "Windows":
            extractor = WindowsBrowserExtractor()
        elif platform.system() == "Linux":
            extractor = LinuxBrowserExtractor()
        else:
            return {"error": [{"password": "OS not supported for browser extraction."}]}

        browsers = ["Chrome", "Edge", "Brave", "Chromium"]
        return {b: extractor.extract(b) for b in browsers}
