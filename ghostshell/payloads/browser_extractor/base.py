import shutil
import sqlite3
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from .firefox import (
    discover_firefox_profiles,
    extract_firefox_cookies,
    extract_firefox_history,
    extract_firefox_passwords,
)

SUPPORTED_BROWSERS = ["Chrome", "Edge", "Brave", "Chromium", "Firefox", "Safari"]


def normalize_browsers(browsers: Optional[Sequence[str]]) -> List[str]:
    """Normalize user-supplied browser names against SUPPORTED_BROWSERS."""
    if not browsers:
        return list(SUPPORTED_BROWSERS)

    lookup = {b.lower(): b for b in SUPPORTED_BROWSERS}
    result: List[str] = []
    for raw in browsers:
        canonical = lookup.get(raw.strip().lower())
        if canonical and canonical not in result:
            result.append(canonical)
    return result


class BaseBrowserExtractor(ABC):
    """
    Abstract Base Class for Browser Data Extractors.
    All OS-specific extractors inherit from this.
    """

    def __init__(self) -> None:
        self.output: List[Dict[str, str]] = []

    @abstractmethod
    def get_base_paths(self, browser: str) -> List[Path]:
        """Return candidate root/User Data directories for a Chromium browser."""
        pass

    def get_firefox_base_paths(self) -> List[Path]:
        """Return candidate root directories containing Firefox profiles."""
        return []

    @abstractmethod
    def get_encryption_key(self, local_state_path: Path) -> bytes:
        """Extract the encryption key from Local State."""
        pass

    @abstractmethod
    def decrypt_password(self, encrypted_password: bytes, key: bytes) -> str:
        """Decrypt a Chromium encrypted secret using the OS key."""
        pass

    def extract_safari_passwords(
        self, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Safari password extraction (macOS only; empty on other platforms)."""
        return []

    def extract_safari_history(
        self, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Safari history extraction (macOS only; empty on other platforms)."""
        return []

    def extract_safari_cookies(
        self, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Safari cookies extraction (macOS only; empty on other platforms)."""
        return []

    def get_chrome_datetime(self, chrome_date: int) -> datetime:
        """Convert Chrome microsecond time format to datetime."""
        return datetime(1601, 1, 1) + timedelta(microseconds=chrome_date)

    @staticmethod
    def _profile_sort_key(path: Path) -> Tuple[int, str]:
        name = path.name
        if name.lower() == "default":
            return (0, name)
        if name.lower().startswith("profile "):
            return (1, name)
        return (2, name)

    @classmethod
    def discover_profiles(
        cls, base_dir: Path, db_rel_paths: Sequence[Path]
    ) -> List[Tuple[str, Path]]:
        """Discover all profile directories under *base_dir* containing any *db_rel_paths*."""
        if not base_dir.exists() or not base_dir.is_dir():
            return []

        # Allow base_dir itself to be a single profile directory (e.g. via --additional-paths)
        for rel in db_rel_paths:
            direct = base_dir / rel
            if direct.exists() and direct.is_file():
                return [(base_dir.name, direct)]

        profiles: List[Tuple[str, Path]] = []
        children = sorted(
            (c for c in base_dir.iterdir() if c.is_dir()),
            key=cls._profile_sort_key,
        )
        for child in children:
            for rel in db_rel_paths:
                candidate = child / rel
                if candidate.exists() and candidate.is_file():
                    profiles.append((child.name, candidate))
                    break
        return profiles

    @staticmethod
    def _find_local_state(
        db_path: Path, explicit_local_states: Sequence[Path]
    ) -> Optional[Path]:
        """Locate the Local State file corresponding to a Chromium profile DB."""
        for candidate in (
            db_path.parent.parent / "Local State",
            db_path.parent.parent.parent / "Local State",
            db_path.parent / "Local State",
            *explicit_local_states,
        ):
            if candidate.exists() and candidate.is_file():
                return candidate
        return None

    def _resolve_chromium_targets(
        self,
        browser: str,
        db_rel_paths: Sequence[Path],
        additional_paths: Sequence[Path] = (),
    ) -> List[Tuple[str, Optional[Path], Path]]:
        """Return deduplicated (profile_name, local_state_path, db_path) tuples."""
        targets: List[Tuple[str, Optional[Path], Path]] = []
        seen_dbs: set[Path] = set()

        explicit_local_states = [
            p for p in additional_paths if p.is_file() and p.name == "Local State"
        ]
        target_filenames = {rel.name for rel in db_rel_paths}

        def _add_target(
            profile_name: str, db_path: Path, base_dir: Optional[Path] = None
        ) -> None:
            try:
                resolved = db_path.resolve()
            except OSError:
                resolved = db_path
            if resolved in seen_dbs or not db_path.exists():
                return
            seen_dbs.add(resolved)

            local_state: Optional[Path] = None
            if base_dir is not None and (base_dir / "Local State").exists():
                local_state = base_dir / "Local State"
            if local_state is None:
                local_state = self._find_local_state(db_path, explicit_local_states)
            targets.append((profile_name, local_state, db_path))

        base_dirs = list(self.get_base_paths(browser))
        for extra in additional_paths:
            if extra.is_dir():
                base_dirs.append(extra)
            elif extra.is_file() and extra.name in target_filenames:
                prof_name = (
                    extra.parent.parent.name
                    if extra.parent.name == "Network"
                    else extra.parent.name
                )
                _add_target(prof_name, extra)

        for base_dir in base_dirs:
            for prof_name, db_path in self.discover_profiles(base_dir, db_rel_paths):
                _add_target(prof_name, db_path, base_dir)

        return targets

    def extract(
        self, browser: str, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Extract saved passwords across all discovered profiles for *browser*."""
        if browser == "Firefox":
            profiles = discover_firefox_profiles(
                self.get_firefox_base_paths(), additional_paths
            )
            return extract_firefox_passwords(profiles)
        if browser == "Safari":
            return self.extract_safari_passwords(additional_paths)

        targets = self._resolve_chromium_targets(
            browser, [Path("Login Data")], additional_paths
        )
        output: List[Dict[str, str]] = []

        for idx, (profile_name, local_state_path, login_data_path) in enumerate(
            targets
        ):
            if not local_state_path or not local_state_path.exists():
                continue

            key = self.get_encryption_key(local_state_path)
            if not key:
                continue

            filename = Path(f"TempPasswordDB_{browser}_{idx}.db")
            shutil.copy2(login_data_path, filename)

            try:
                db = sqlite3.connect(filename)
                cursor = db.cursor()
                cursor.execute(
                    "SELECT origin_url, action_url, username_value, password_value, date_created, date_last_used "
                    "FROM logins ORDER BY date_created"
                )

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
                        "profile": profile_name,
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
            except Exception:
                continue
            finally:
                try:
                    filename.unlink(missing_ok=True)
                except OSError:
                    pass

        return output

    def extract_history(
        self, browser: str, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Extract browser history across all discovered profiles for *browser*."""
        if browser == "Firefox":
            profiles = discover_firefox_profiles(
                self.get_firefox_base_paths(), additional_paths
            )
            return extract_firefox_history(profiles)
        if browser == "Safari":
            return self.extract_safari_history(additional_paths)

        targets = self._resolve_chromium_targets(
            browser, [Path("History")], additional_paths
        )
        output: List[Dict[str, str]] = []

        for idx, (profile_name, _, history_path) in enumerate(targets):
            filename = Path(f"TempHistoryDB_{browser}_{idx}.db")
            shutil.copy2(history_path, filename)

            try:
                db = sqlite3.connect(filename)
                cursor = db.cursor()
                cursor.execute(
                    "SELECT url, title, visit_count, last_visit_time FROM urls ORDER BY last_visit_time DESC LIMIT 100"
                )

                for row in cursor.fetchall():
                    url: str = row[0]
                    title: str = row[1]
                    visit_count: int = row[2]
                    last_visit_time: int = row[3]

                    temp_obj: Dict[str, str] = {
                        "profile": profile_name,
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
            except Exception:
                continue
            finally:
                try:
                    filename.unlink(missing_ok=True)
                except OSError:
                    pass

        return output

    def extract_cookies(
        self, browser: str, additional_paths: Sequence[Path] = ()
    ) -> List[Dict[str, str]]:
        """Extract browser cookies across all discovered profiles for *browser*."""
        if browser == "Firefox":
            profiles = discover_firefox_profiles(
                self.get_firefox_base_paths(), additional_paths
            )
            return extract_firefox_cookies(profiles)
        if browser == "Safari":
            return self.extract_safari_cookies(additional_paths)

        targets = self._resolve_chromium_targets(
            browser,
            [Path("Network") / "Cookies", Path("Cookies")],
            additional_paths,
        )
        output: List[Dict[str, str]] = []

        for idx, (profile_name, local_state_path, cookies_path) in enumerate(targets):
            if not local_state_path or not local_state_path.exists():
                continue

            key = self.get_encryption_key(local_state_path)
            if not key:
                continue

            filename = Path(f"TempCookiesDB_{browser}_{idx}.db")
            shutil.copy2(cookies_path, filename)

            try:
                db = sqlite3.connect(filename)
                cursor = db.cursor()
                cursor.execute(
                    "SELECT host_key, name, path, encrypted_value, expires_utc FROM cookies"
                )

                for row in cursor.fetchall():
                    host: str = row[0]
                    name: str = row[1]
                    path: str = row[2]
                    encrypted_value: bytes = row[3]
                    expires_utc: int = row[4]

                    value: str = self.decrypt_password(encrypted_value, key)

                    temp_obj: Dict[str, str] = {
                        "profile": profile_name,
                        "host": host,
                        "name": name,
                        "path": path,
                        "value": value,
                    }

                    if expires_utc:
                        temp_obj["expires_utc"] = str(
                            self.get_chrome_datetime(expires_utc)
                        )

                    output.append(temp_obj)

                cursor.close()
                db.close()
            except Exception:
                continue
            finally:
                try:
                    filename.unlink(missing_ok=True)
                except OSError:
                    pass

        return output
