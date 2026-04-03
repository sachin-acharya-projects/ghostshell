import os
import shutil
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple


class BaseBrowserExtractor(ABC):
    """
    Abstract Base Class for Browser Password Extractors.
    All OS-specific extractors should inherit from this.
    """

    def __init__(self) -> None:
        self.output: List[Dict[str, str]] = []

    @abstractmethod
    def get_local_path(self, browser: str) -> Optional[Tuple[str, str]]:
        """Return (local_state_path, login_data_path) for the given browser"""
        pass

    @abstractmethod
    def get_encryption_key(self, local_state_path: str) -> bytes:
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

        if not os.path.exists(local_state_path) or not os.path.exists(local_data_path):
            return []

        key = self.get_encryption_key(local_state_path)
        if not key:
            return []

        filename = f"TempPasswordDB_{browser}.db"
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
                os.remove(filename)
            except OSError:
                pass
