import base64
import json
import os
from pathlib import Path
from typing import Optional, Tuple, cast

from Crypto.Cipher import AES

from .base import BaseBrowserExtractor


class WindowsBrowserExtractor(BaseBrowserExtractor):
    """
    Windows specific implementation leveraging win32crypt and DPAPI.
    """

    BROWSER_PATHS = {
        "Chrome": ("Google", "Chrome"),
        "Edge": ("Microsoft", "Edge"),
        "Brave": ("BraveSoftware", "Brave-Browser"),
        "Chromium": ("Chromium", ""),
    }

    def __init__(self) -> None:
        super().__init__()
        self._user_local = Path(os.environ.get("USERPROFILE", "")) / "AppData" / "Local"

    def _get_base_path(self, browser: str) -> Optional[Path]:
        if browser not in self.BROWSER_PATHS:
            return None
        vendor, name = self.BROWSER_PATHS[browser]
        return self._user_local / vendor / name / "User Data"

    def get_local_path(self, browser: str) -> Optional[Tuple[Path, Path]]:
        base = self._get_base_path(browser)
        if not base:
            return None

        local_state_path = base / "Local State"
        login_data_path = base / "Default" / "Login Data"

        return local_state_path, login_data_path

    def get_history_path(self, browser: str) -> Optional[Path]:
        base = self._get_base_path(browser)
        if not base:
            return None
        return base / "Default" / "History"

    def get_cookies_path(self, browser: str) -> Optional[Path]:
        base = self._get_base_path(browser)
        if not base:
            return None
        # Modern Chrome stores cookies in Network/Cookies
        network_cookies = base / "Default" / "Network" / "Cookies"
        if network_cookies.exists():
            return network_cookies
        return base / "Default" / "Cookies"

    def get_encryption_key(self, local_state_path: Path) -> bytes:
        try:
            import win32crypt  # type: ignore
        except ImportError:
            return b""

        try:
            with open(local_state_path, "r", encoding="utf-8") as file:
                state_data = json.loads(file.read())

            encoded_key = str(state_data.get("os_crypt", {}).get("encrypted_key", ""))
            key = base64.b64decode(encoded_key)[5:]
            return cast(
                bytes, win32crypt.CryptUnprotectData(key, None, None, None, 0)[1]
            )
        except Exception:
            return b""

    def decrypt_password(self, encrypted_password: bytes, key: bytes) -> str:
        try:
            iv = encrypted_password[3:15]
            password_payload = encrypted_password[15:]
            cipher = AES.new(key, AES.MODE_GCM, iv)
            return cipher.decrypt(password_payload)[:-16].decode()
        except Exception:
            try:
                import win32crypt  # type: ignore

                decrypted = win32crypt.CryptUnprotectData(
                    encrypted_password, None, None, None, 0
                )[1]
                return str(decrypted)
            except Exception:
                return ""
