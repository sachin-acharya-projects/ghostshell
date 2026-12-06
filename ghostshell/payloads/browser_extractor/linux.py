import os
from contextlib import closing
from pathlib import Path
from typing import Dict, List

from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2

from .base import BaseBrowserExtractor


class LinuxBrowserExtractor(BaseBrowserExtractor):
    """
    Linux specific implementation extracting from standard ~/.config, Snap,
    and Flatpak browser directories using dbus secretstorage.
    """

    BROWSER_REL_DIRS: Dict[str, List[str]] = {
        "Chrome": ["google-chrome"],
        "Chromium": ["chromium"],
        "Brave": ["BraveSoftware/Brave-Browser"],
        "Edge": ["microsoft-edge"],
    }

    EXTRA_HOME_DIRS: Dict[str, List[str]] = {
        "Chrome": [".var/app/com.google.Chrome/config/google-chrome"],
        "Chromium": [
            "snap/chromium/common/chromium",
            ".var/app/org.chromium.Chromium/config/chromium",
        ],
        "Brave": [
            "snap/brave/current/.config/BraveSoftware/Brave-Browser",
            "snap/brave/common/.config/BraveSoftware/Brave-Browser",
            ".var/app/com.brave.Browser/config/BraveSoftware/Brave-Browser",
        ],
        "Edge": [".var/app/com.microsoft.Edge/config/microsoft-edge"],
    }

    def __init__(self) -> None:
        super().__init__()
        self._home_path = Path(os.path.expanduser("~"))
        self._config_path = Path(os.path.expanduser("~/.config"))

    def get_base_paths(self, browser: str) -> List[Path]:
        paths: List[Path] = []
        for rel in self.BROWSER_REL_DIRS.get(browser, []):
            paths.append(self._config_path / rel)
        for rel in self.EXTRA_HOME_DIRS.get(browser, []):
            paths.append(self._home_path / rel)
        return paths

    def get_firefox_base_paths(self) -> List[Path]:
        return [
            self._home_path / ".mozilla" / "firefox",
            self._home_path / "snap" / "firefox" / "common" / ".mozilla" / "firefox",
            self._home_path
            / ".var"
            / "app"
            / "org.mozilla.firefox"
            / ".mozilla"
            / "firefox",
        ]

    def get_encryption_key(self, local_state_path: Path) -> bytes:
        try:
            import secretstorage
        except ImportError:
            return b"peanuts"

        try:
            with closing(secretstorage.dbus_init()) as bus:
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
