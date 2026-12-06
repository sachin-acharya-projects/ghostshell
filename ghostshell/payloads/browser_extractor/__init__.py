import platform
from typing import Any, Dict, List

from .base import SUPPORTED_BROWSERS, BaseBrowserExtractor
from .linux import LinuxBrowserExtractor
from .windows import WindowsBrowserExtractor

__all__ = ["BrowserPasswordExtractor"]


class BrowserPasswordExtractor:
    """
    Unified entrypoint Factory dynamically instantiating the robust Browser
    extractor depending on the executing platform infrastructure.
    """

    def _get_extractor(self) -> BaseBrowserExtractor | Dict[str, List[Dict[str, str]]]:
        if platform.system() == "Windows":
            return WindowsBrowserExtractor()
        elif platform.system() == "Linux":
            return LinuxBrowserExtractor()
        return {"error": [{"password": "OS not supported for browser extraction."}]}

    def extract_passwords(self) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        return {b: extractor.extract(b) for b in SUPPORTED_BROWSERS}

    def extract_history(self) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        return {b: extractor.extract_history(b) for b in SUPPORTED_BROWSERS}

    def extract_cookies(self) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        return {b: extractor.extract_cookies(b) for b in SUPPORTED_BROWSERS}

    def extract_all(self) -> Dict[str, Any]:
        return {
            "passwords": self.extract_passwords(),
            "history": self.extract_history(),
            "cookies": self.extract_cookies(),
        }
