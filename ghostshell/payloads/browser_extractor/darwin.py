import shutil
import sqlite3
import struct
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Sequence

from Crypto.Cipher import AES
from Crypto.Protocol.KDF import PBKDF2

from .base import BaseBrowserExtractor

_COCOA_EPOCH = datetime(2001, 1, 1, tzinfo=timezone.utc)


def _cocoa_time(seconds: float) -> str:
    dt = _COCOA_EPOCH + timedelta(seconds=seconds)
    return str(dt.replace(tzinfo=None))


def _read_c_string(buf: bytes, offset: int, limit: int) -> str:
    if offset <= 0 or offset >= limit:
        return ""
    end = buf.find(b"\x00", offset, limit)
    if end == -1:
        end = limit
    return buf[offset:end].decode("utf-8", errors="replace")


def parse_binary_cookies(
    raw: bytes, profile_name: str = "Safari"
) -> List[Dict[str, str]]:
    """Parse Safari's Cookies.binarycookies binary format."""
    if len(raw) < 8 or raw[:4] != b"cook":
        return []

    num_pages = struct.unpack(">I", raw[4:8])[0]
    header_end = 8 + num_pages * 4
    if len(raw) < header_end:
        return []

    page_sizes = struct.unpack(f">{num_pages}I", raw[8:header_end])
    pos = header_end
    cookies: List[Dict[str, str]] = []

    for page_size in page_sizes:
        page = raw[pos : pos + page_size]
        pos += page_size
        if len(page) < 8:
            continue

        num_cookies = struct.unpack("<I", page[4:8])[0]
        offsets_end = 8 + num_cookies * 4
        if len(page) < offsets_end:
            continue

        cookie_offsets = struct.unpack(f"<{num_cookies}I", page[8:offsets_end])
        for offset in cookie_offsets:
            if offset + 56 > len(page):
                continue
            c_size = struct.unpack("<I", page[offset : offset + 4])[0]
            if offset + c_size > len(page) or c_size < 56:
                continue

            url_off, name_off, path_off, val_off = struct.unpack(
                "<4I", page[offset + 16 : offset + 32]
            )
            exp_cocoa = struct.unpack("<d", page[offset + 40 : offset + 48])[0]

            c_slice = page[offset : offset + c_size]
            item: Dict[str, str] = {
                "profile": profile_name,
                "host": _read_c_string(c_slice, url_off, c_size),
                "name": _read_c_string(c_slice, name_off, c_size),
                "path": _read_c_string(c_slice, path_off, c_size),
                "value": _read_c_string(c_slice, val_off, c_size),
            }
            if exp_cocoa:
                try:
                    item["expires_utc"] = _cocoa_time(exp_cocoa)
                except OverflowError:
                    pass
            cookies.append(item)

    return cookies


class MacOSBrowserExtractor(BaseBrowserExtractor):
    """
    macOS specific extractor supporting Chrome, Edge, Brave, Chromium,
    Firefox, and Safari across all available profiles.
    """

    BROWSER_DIRS: Dict[str, str] = {
        "Chrome": "Google/Chrome",
        "Edge": "Microsoft Edge",
        "Brave": "BraveSoftware/Brave-Browser",
        "Chromium": "Chromium",
    }

    KEYCHAIN_SERVICES: Dict[str, str] = {
        "Google": "Chrome Safe Storage",
        "Microsoft Edge": "Microsoft Edge Safe Storage",
        "BraveSoftware": "Brave Safe Storage",
        "Chromium": "Chromium Safe Storage",
    }

    def __init__(self) -> None:
        super().__init__()
        self._home = Path.home()
        self._app_support = self._home / "Library" / "Application Support"

    def get_base_paths(self, browser: str) -> List[Path]:
        rel = self.BROWSER_DIRS.get(browser)
        if not rel:
            return []
        return [self._app_support / rel]

    def get_firefox_base_paths(self) -> List[Path]:
        return [self._app_support / "Firefox" / "Profiles"]

    def get_encryption_key(self, local_state_path: Path) -> bytes:
        service = "Chrome Safe Storage"
        path_str = str(local_state_path)
        for marker, svc in self.KEYCHAIN_SERVICES.items():
            if marker in path_str:
                service = svc
                break

        try:
            secret = subprocess.check_output(
                ["security", "find-generic-password", "-wa", service],
                stderr=subprocess.DEVNULL,
            ).strip()
            if secret:
                return secret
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

            key_str = key.decode("utf-8", errors="ignore")
            derived_key = PBKDF2(key_str, b"saltysalt", 16, count=1003)
            cipher = AES.new(derived_key, AES.MODE_CBC, IV=b" " * 16)
            decrypted = cipher.decrypt(encrypted_password)
            pad_len = decrypted[-1]
            if isinstance(pad_len, int) and 1 <= pad_len <= 16:
                decrypted = decrypted[:-pad_len]
            return decrypted.decode("utf-8")
        except Exception:
            return ""

    def extract_safari_history(
        self, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        candidates: List[Path] = [self._home / "Library" / "Safari" / "History.db"]
        for extra in additional_paths:
            if extra.is_file() and extra.name == "History.db":
                candidates.append(extra)
            elif extra.is_dir() and (extra / "History.db").exists():
                candidates.append(extra / "History.db")

        output: List[Dict[str, str]] = []
        seen: set[Path] = set()
        for idx, history_db in enumerate(candidates):
            if not history_db.exists():
                continue
            resolved = history_db.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)

            temp_db = Path(f"TempSafariHistory_{idx}.db")
            shutil.copy2(history_db, temp_db)
            try:
                db = sqlite3.connect(temp_db)
                cursor = db.cursor()
                cursor.execute(
                    "SELECT hi.url, hv.title, hi.visit_count, hv.visit_time "
                    "FROM history_items hi LEFT JOIN history_visits hv "
                    "ON hv.history_item = hi.id "
                    "ORDER BY hv.visit_time DESC LIMIT 100"
                )
                for row in cursor.fetchall():
                    item: Dict[str, str] = {
                        "profile": "Safari",
                        "url": str(row[0] or ""),
                        "title": str(row[1] or ""),
                        "visit_count": str(row[2] or 0),
                    }
                    if row[3]:
                        item["last_visit_time"] = _cocoa_time(float(row[3]))
                    output.append(item)
                cursor.close()
                db.close()
            except Exception:
                continue
            finally:
                temp_db.unlink(missing_ok=True)
        return output

    def extract_safari_cookies(
        self, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        candidates: List[Path] = [
            self._home / "Library" / "Cookies" / "Cookies.binarycookies",
            self._home
            / "Library"
            / "Containers"
            / "com.apple.Safari"
            / "Data"
            / "Library"
            / "Cookies"
            / "Cookies.binarycookies",
        ]
        for extra in additional_paths:
            if extra.is_file() and extra.name.endswith(".binarycookies"):
                candidates.append(extra)
            elif extra.is_dir() and (extra / "Cookies.binarycookies").exists():
                candidates.append(extra / "Cookies.binarycookies")

        output: List[Dict[str, str]] = []
        seen: set[Path] = set()
        for cookie_file in candidates:
            if not cookie_file.exists():
                continue
            resolved = cookie_file.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                output.extend(parse_binary_cookies(cookie_file.read_bytes()))
            except Exception:
                continue
        return output
