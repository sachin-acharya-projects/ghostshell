import shutil
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SUPPORTED_BROWSERS = ["Chrome", "Edge", "Brave", "Chromium"]


class BaseBrowserExtractor(ABC):
    """
    Abstract Base Class for Browser Password Extractors.
    All OS-specific extractors should inherit from this.
    """

    def __init__(self) -> None:
        self.output: List[Dict[str, str]] = []

    @abstractmethod
    def get_local_path(self, browser: str) -> Optional[Tuple[Path, Path]]:
        """Return (local_state_path, login_data_path) for the given browser"""
        pass

    @abstractmethod
    def get_history_path(self, browser: str) -> Optional[Path]:
        """Return the path to the history database for the given browser"""
        pass

    @abstractmethod
    def get_cookies_path(self, browser: str) -> Optional[Path]:
        """Return the path to the cookies database for the given browser"""
        pass

    @abstractmethod
    def get_encryption_key(self, local_state_path: Path) -> bytes:
        """Extract the encryption key from Local State"""
        pass

    @abstractmethod
    def decrypt_password(self, encrypted_password: bytes, key: bytes) -> str:
        """Decrypt the raw password using the key"""
        pass

    def get_chrome_datetime(self, chrome_date: int) -> datetime:
        """Convert chrome microsecond time format to datetime"""
        return datetime(1601, 1, 1) + timedelta(microseconds=chrome_date)

    def extract(self, browser: str) -> List[Dict[str, str]]:
        """Template pattern for extraction."""
        paths = self.get_local_path(browser)
        if not paths:
            return []

        local_state_path, local_data_path = paths

        if not local_state_path.exists() or not local_data_path.exists():
            return []

        key = self.get_encryption_key(local_state_path)
        if not key:
            return []

        filename = Path(f"TempPasswordDB_{browser}.db")
        shutil.copy(local_data_path, filename)

        try:
            db = sqlite3.connect(filename)
            cursor = db.cursor()
            cursor.execute(
                "SELECT origin_url, action_url, username_value, password_value, date_created, date_last_used "
                "FROM logins ORDER BY date_created"
            )

            output = []
            for row in cursor.fetchall():
                origin_url: str = row[0]
                action_url: str = row[1]
                username: str = row[2]
                password: str = self.decrypt_password(row[3], key)
                date_created: int = row[4]
                date_last_used: int = row[5]

                if not username and not password:
                    continue

                temp_obj: Dict[str, str] = {
                    "origin_url": origin_url,
                    "action_url": action_url,
                    "username": username,
                    "password": password,
                }

                if date_created and date_created != 86400000000:
                    temp_obj["date_created"] = str(
                        self.get_chrome_datetime(date_created)
                    )
                if date_last_used and date_last_used != 86400000000:
                    temp_obj["date_last_used"] = str(
                        self.get_chrome_datetime(date_last_used)
                    )

                output.append(temp_obj)

            cursor.close()
            db.close()
            return output
        except Exception:
            return []
        finally:
            try:
                filename.unlink(missing_ok=True)
            except OSError:
                pass

    def extract_history(self, browser: str) -> List[Dict[str, str]]:
        """Extract browser history (URLs and visits)."""
        history_path = self.get_history_path(browser)
        if not history_path or not history_path.exists():
            return []

        filename = Path(f"TempHistoryDB_{browser}.db")
        shutil.copy(history_path, filename)

        try:
            db = sqlite3.connect(filename)
            cursor = db.cursor()
            cursor.execute(
                "SELECT url, title, visit_count, last_visit_time FROM urls ORDER BY last_visit_time DESC LIMIT 100"
            )

            output = []
            for row in cursor.fetchall():
                url: str = row[0]
                title: str = row[1]
                visit_count: int = row[2]
                last_visit_time: int = row[3]

                temp_obj: Dict[str, str] = {
                    "url": url,
                    "title": title,
                    "visit_count": str(visit_count),
                }

                if last_visit_time:
                    temp_obj["last_visit_time"] = str(
                        self.get_chrome_datetime(last_visit_time)
                    )

                output.append(temp_obj)

            cursor.close()
            db.close()
            return output
        except Exception:
            return []
        finally:
            try:
                filename.unlink(missing_ok=True)
            except OSError:
                pass

    def extract_cookies(self, browser: str) -> List[Dict[str, str]]:
        """Extract browser cookies."""
        paths = self.get_local_path(browser)
        cookies_path = self.get_cookies_path(browser)

        if not paths or not cookies_path or not cookies_path.exists():
            return []

        local_state_path = paths[0]
        if not local_state_path.exists():
            return []

        key = self.get_encryption_key(local_state_path)
        if not key:
            return []

        filename = Path(f"TempCookiesDB_{browser}.db")
        shutil.copy(cookies_path, filename)

        try:
            db = sqlite3.connect(filename)
            cursor = db.cursor()
            cursor.execute(
                "SELECT host_key, name, path, encrypted_value, expires_utc FROM cookies"
            )

            output = []
            for row in cursor.fetchall():
                host: str = row[0]
                name: str = row[1]
                path: str = row[2]
                encrypted_value: bytes = row[3]
                expires_utc: int = row[4]

                # Reuse decrypt_password logic as it's the same encryption
                value: str = self.decrypt_password(encrypted_value, key)

                temp_obj: Dict[str, str] = {
                    "host": host,
                    "name": name,
                    "path": path,
                    "value": value,
                }

                if expires_utc:
                    temp_obj["expires_utc"] = str(self.get_chrome_datetime(expires_utc))

                output.append(temp_obj)

            cursor.close()
            db.close()
            return output
        except Exception:
            return []
        finally:
            try:
                filename.unlink(missing_ok=True)
            except OSError:
                pass
