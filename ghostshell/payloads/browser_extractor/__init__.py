import platform
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .base import BaseBrowserExtractor, normalize_browsers
from .darwin import MacOSBrowserExtractor
from .linux import LinuxBrowserExtractor
from .windows import WindowsBrowserExtractor

__all__ = ["BrowserPasswordExtractor"]


class BrowserPasswordExtractor:
    """
    Unified entrypoint Factory dynamically instantiating the Browser
    extractor depending on the executing platform.
    """

    def _get_extractor(self) -> BaseBrowserExtractor | Dict[str, List[Dict[str, str]]]:
        system = platform.system()
        if system == "Windows":
            return WindowsBrowserExtractor()
        if system == "Linux":
            return LinuxBrowserExtractor()
        if system == "Darwin":
            return MacOSBrowserExtractor()
        return {"error": [{"password": "OS not supported for browser extraction."}]}

    @staticmethod
    def _coerce_paths(additional_paths: Optional[Sequence[str]]) -> List[Path]:
        if not additional_paths:
            return []
        return [Path(p).expanduser() for p in additional_paths if p.strip()]

    def extract_passwords(
        self,
        browsers: Optional[Sequence[str]] = None,
        additional_paths: Optional[Sequence[str]] = None,
    ) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        selected = normalize_browsers(browsers)
        paths = self._coerce_paths(additional_paths)
        return {b: extractor.extract(b, additional_paths=paths) for b in selected}

    def extract_history(
        self,
        browsers: Optional[Sequence[str]] = None,
        additional_paths: Optional[Sequence[str]] = None,
    ) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        selected = normalize_browsers(browsers)
        paths = self._coerce_paths(additional_paths)
        return {
            b: extractor.extract_history(b, additional_paths=paths) for b in selected
        }

    def extract_cookies(
        self,
        browsers: Optional[Sequence[str]] = None,
        additional_paths: Optional[Sequence[str]] = None,
    ) -> Dict[str, List[Dict[str, str]]]:
        extractor = self._get_extractor()
        if isinstance(extractor, dict):
            return extractor

        selected = normalize_browsers(browsers)
        paths = self._coerce_paths(additional_paths)
        return {
            b: extractor.extract_cookies(b, additional_paths=paths) for b in selected
        }

    def extract_all(
        self,
        browsers: Optional[Sequence[str]] = None,
        additional_paths: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        return {
            "passwords": self.extract_passwords(
                browsers=browsers, additional_paths=additional_paths
            ),
            "history": self.extract_history(
                browsers=browsers, additional_paths=additional_paths
            ),
            "cookies": self.extract_cookies(
                browsers=browsers, additional_paths=additional_paths
            ),
        }
