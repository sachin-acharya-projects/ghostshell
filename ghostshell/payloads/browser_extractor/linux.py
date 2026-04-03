import os
from typing import Optional, Tuple

from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2

from .base import BaseBrowserExtractor


class LinuxBrowserExtractor(BaseBrowserExtractor):
    """
    Linux specific implementation natively extracting from OS Keyrings
    utilizing dbus secretstorage and cryptographic pipelines.
    """

    BROWSER_PATHS = {
        "Chrome": ("google-chrome", "Default"),
        "Chromium": ("chromium", "Default"),
        "Brave": ("BraveSoftware/Brave-Browser", "Default"),
        "Edge": ("microsoft-edge", "Default"),
    }

    def __init__(self) -> None:
        super().__init__()
        self._config_path: str = os.path.expanduser("~/.config")

    def get_local_path(self, browser: str) -> Optional[Tuple[str, str]]:
        if browser not in self.BROWSER_PATHS:
            return None

        dir_name, profile = self.BROWSER_PATHS[browser]
        local_state_path = os.path.join(self._config_path, dir_name, "Local State")
        login_data_path = os.path.join(
            self._config_path, dir_name, profile, "Login Data"
        )

        return local_state_path, login_data_path

    def get_encryption_key(self, local_state_path: str) -> bytes:
        try:
            import secretstorage
        except ImportError:
            return b"peanuts"

        try:
            bus = secretstorage.dbus_init()
            collection = secretstorage.get_default_collection(bus)
            for item in collection.get_all_items():
                if item.get_label() in (
                    "Chrome Safe Storage",
                    "Chromium Safe Storage",
                    "Brave Safe Storage",
                    "Edge Safe Storage",
                ):
                    return item.get_secret()
        except Exception:
            pass
        return b"peanuts"

    def decrypt_password(self, encrypted_password: bytes, key: bytes) -> str:
        if not encrypted_password:
            return ""

        try:
            if encrypted_password.startswith(b"v10") or encrypted_password.startswith(
                b"v11"
            ):
                encrypted_password = encrypted_password[3:]

            key_str: str = str(key.decode("utf-8", errors="ignore"))
            derived_key = PBKDF2(key_str, b"saltysalt", 16, count=1)
            cipher = AES.new(derived_key, AES.MODE_CBC, IV=b" " * 16)

            decrypted = cipher.decrypt(encrypted_password)

            pad_len = decrypted[-1]
            if isinstance(pad_len, int):
                decrypted = decrypted[:-pad_len]

            return decrypted.decode("utf-8")
        except Exception:
            return ""
