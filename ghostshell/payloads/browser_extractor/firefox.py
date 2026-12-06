import base64
import json
import shutil
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from Crypto.Cipher import AES, DES3
from Crypto.Hash import HMAC, SHA1, SHA256
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Util.asn1 import DerObjectId, DerOctetString, DerSequence

_OID_PBES2 = "1.2.840.113549.1.5.13"


def _unpad_pkcs7(data: bytes) -> bytes:
    if not data:
        return data
    pad_len = data[-1]
    if 1 <= pad_len <= 16 and data.endswith(bytes([pad_len]) * pad_len):
        return data[:-pad_len]
    return data


def _decrypt_nss_pbes2(
    global_salt: bytes,
    master_password: bytes,
    kdf_seq: DerSequence,
    enc_seq: DerSequence,
    ciphertext: bytes,
) -> Optional[bytes]:
    kdf_params = DerSequence()
    kdf_params.decode(bytes(kdf_seq[1]))
    entry_salt = DerOctetString()
    entry_salt.decode(bytes(kdf_params[0]))
    iterations = int(kdf_params[1])
    key_len = (
        int(kdf_params[2])
        if len(kdf_params) > 2 and isinstance(kdf_params[2], int)
        else 32
    )

    enc_params = DerOctetString()
    enc_params.decode(bytes(enc_seq[1]))
    iv_raw = enc_params.payload
    iv = (b"\x04\x0e" + iv_raw) if len(iv_raw) == 14 else iv_raw[:16]

    k = SHA1.new(global_salt + master_password).digest()
    derived = PBKDF2(
        k,
        entry_salt.payload,
        dkLen=key_len,
        count=iterations,
        hmac_hash_module=SHA256,
    )
    decrypted = AES.new(derived, AES.MODE_CBC, iv).decrypt(ciphertext)
    return _unpad_pkcs7(decrypted)


def _decrypt_nss_3des(
    global_salt: bytes,
    master_password: bytes,
    algo_params: DerSequence,
    ciphertext: bytes,
) -> Optional[bytes]:
    entry_salt_obj = DerOctetString()
    entry_salt_obj.decode(bytes(algo_params[0]))
    entry_salt = entry_salt_obj.payload

    hp = SHA1.new(global_salt + master_password).digest()
    pes = entry_salt + b"\x00" * max(0, 20 - len(entry_salt))
    chp = SHA1.new(hp + entry_salt).digest()
    k1 = HMAC.new(chp, pes + entry_salt, SHA1).digest()
    tk = HMAC.new(chp, pes, SHA1).digest()
    k2 = HMAC.new(chp, tk + entry_salt, SHA1).digest()
    k = k1 + k2
    key = k[:24]
    iv = k[-8:]
    decrypted = DES3.new(key, DES3.MODE_CBC, iv).decrypt(ciphertext)
    return _unpad_pkcs7(decrypted)


def _get_nss_master_key(
    key4_path: Path, master_password: bytes = b""
) -> Optional[bytes]:
    if not key4_path.exists():
        return None

    temp_db = Path(f"TempFirefoxKey4_{id(key4_path)}.db")
    shutil.copy2(key4_path, temp_db)
    try:
        db = sqlite3.connect(temp_db)
        cursor = db.cursor()
        cursor.execute("SELECT item1 FROM metadata WHERE id = 'password'")
        meta_row = cursor.fetchone()
        if not meta_row:
            cursor.close()
            db.close()
            return None
        global_salt = bytes(meta_row[0])

        cursor.execute("SELECT a11 FROM nssPrivate WHERE a11 IS NOT NULL")
        rows = cursor.fetchall()
        cursor.close()
        db.close()

        for (a11_raw,) in rows:
            try:
                seq = DerSequence()
                seq.decode(bytes(a11_raw))
                algo = DerSequence()
                algo.decode(bytes(seq[0]))

                oid_obj = DerObjectId()
                oid_obj.decode(bytes(algo[0]))
                oid = str(oid_obj.value)

                ct_obj = DerOctetString()
                ct_obj.decode(bytes(seq[1]))
                ciphertext = ct_obj.payload

                if oid == _OID_PBES2:
                    pbes2_params = DerSequence()
                    pbes2_params.decode(bytes(algo[1]))
                    kdf_seq = DerSequence()
                    kdf_seq.decode(bytes(pbes2_params[0]))
                    enc_seq = DerSequence()
                    enc_seq.decode(bytes(pbes2_params[1]))
                    key = _decrypt_nss_pbes2(
                        global_salt, master_password, kdf_seq, enc_seq, ciphertext
                    )
                else:
                    algo_params = DerSequence()
                    algo_params.decode(bytes(algo[1]))
                    key = _decrypt_nss_3des(
                        global_salt, master_password, algo_params, ciphertext
                    )

                if key and len(key) >= 24:
                    return key[:24]
            except Exception:
                continue
        return None
    except Exception:
        return None
    finally:
        temp_db.unlink(missing_ok=True)


def _decrypt_firefox_field(encoded_b64: str, master_key: bytes) -> str:
    if not encoded_b64:
        return ""
    try:
        raw = base64.b64decode(encoded_b64)
        seq = DerSequence()
        seq.decode(raw)
        algo = DerSequence()
        algo.decode(bytes(seq[1]))
        iv_obj = DerOctetString()
        iv_obj.decode(bytes(algo[1]))
        ct_obj = DerOctetString()
        ct_obj.decode(bytes(seq[2]))

        decrypted = DES3.new(
            master_key[:24], DES3.MODE_CBC, iv_obj.payload[:8]
        ).decrypt(ct_obj.payload)
        return _unpad_pkcs7(decrypted).decode("utf-8", errors="replace")
    except Exception:
        return ""


def discover_firefox_profiles(
    base_dirs: Sequence[Path], additional_paths: Sequence[Path] = ()
) -> List[Path]:
    """Return deduplicated Firefox profile directories containing browser DBs."""
    profile_markers = ("places.sqlite", "cookies.sqlite", "logins.json")
    candidates: List[Path] = []
    seen: set[Path] = set()

    def _add(p: Path) -> None:
        try:
            resolved = p.resolve()
        except OSError:
            resolved = p
        if resolved not in seen and p.exists() and p.is_dir():
            seen.add(resolved)
            candidates.append(p)

    all_roots: List[Path] = [*base_dirs]
    for extra in additional_paths:
        if extra.is_file() and extra.name in profile_markers:
            _add(extra.parent)
        elif extra.is_dir():
            all_roots.append(extra)

    for root in all_roots:
        if not root.exists() or not root.is_dir():
            continue
        if any((root / marker).exists() for marker in profile_markers):
            _add(root)
            continue
        for child in sorted(root.iterdir()):
            if child.is_dir() and any(
                (child / marker).exists() for marker in profile_markers
            ):
                _add(child)

    return candidates


def _firefox_time(microseconds: int) -> str:
    dt = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(
        microseconds=microseconds
    )
    return str(dt.replace(tzinfo=None))


def extract_firefox_passwords(
    profiles: Sequence[Path],
) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    for profile in profiles:
        logins_path = profile / "logins.json"
        key4_path = profile / "key4.db"
        if not logins_path.exists() or not key4_path.exists():
            continue

        master_key = _get_nss_master_key(key4_path)
        if not master_key:
            continue

        try:
            data: Dict[str, Any] = json.loads(logins_path.read_text(encoding="utf-8"))
        except Exception:
            continue

        for entry in data.get("logins", []):
            origin_url = str(entry.get("hostname", ""))
            action_url = str(entry.get("formSubmitURL") or "")
            username = _decrypt_firefox_field(
                str(entry.get("encryptedUsername", "")), master_key
            )
            password = _decrypt_firefox_field(
                str(entry.get("encryptedPassword", "")), master_key
            )
            if not username and not password:
                continue

            item: Dict[str, str] = {
                "profile": profile.name,
                "origin_url": origin_url,
                "action_url": action_url,
                "username": username,
                "password": password,
            }
            created_ms = entry.get("timeCreated")
            last_used_ms = entry.get("timeLastUsed")
            if created_ms:
                item["date_created"] = _firefox_time(int(created_ms) * 1000)
            if last_used_ms:
                item["date_last_used"] = _firefox_time(int(last_used_ms) * 1000)
            output.append(item)

    return output


def extract_firefox_history(profiles: Sequence[Path]) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    for idx, profile in enumerate(profiles):
        places_path = profile / "places.sqlite"
        if not places_path.exists():
            continue

        temp_db = Path(f"TempFirefoxHistory_{idx}.db")
        shutil.copy2(places_path, temp_db)
        try:
            db = sqlite3.connect(temp_db)
            cursor = db.cursor()
            cursor.execute(
                "SELECT url, title, visit_count, last_visit_date "
                "FROM moz_places ORDER BY last_visit_date DESC LIMIT 100"
            )
            for row in cursor.fetchall():
                item: Dict[str, str] = {
                    "profile": profile.name,
                    "url": str(row[0] or ""),
                    "title": str(row[1] or ""),
                    "visit_count": str(row[2] or 0),
                }
                if row[3]:
                    item["last_visit_time"] = _firefox_time(int(row[3]))
                output.append(item)
            cursor.close()
            db.close()
        except Exception:
            pass
        finally:
            temp_db.unlink(missing_ok=True)

    return output


def extract_firefox_cookies(profiles: Sequence[Path]) -> List[Dict[str, str]]:
    output: List[Dict[str, str]] = []
    for idx, profile in enumerate(profiles):
        cookies_path = profile / "cookies.sqlite"
        if not cookies_path.exists():
            continue

        temp_db = Path(f"TempFirefoxCookies_{idx}.db")
        shutil.copy2(cookies_path, temp_db)
        try:
            db = sqlite3.connect(temp_db)
            cursor = db.cursor()
            cursor.execute("SELECT host, name, path, value, expiry FROM moz_cookies")
            for row in cursor.fetchall():
                item: Dict[str, str] = {
                    "profile": profile.name,
                    "host": str(row[0] or ""),
                    "name": str(row[1] or ""),
                    "path": str(row[2] or ""),
                    "value": str(row[3] or ""),
                }
                if row[4]:
                    item["expires_utc"] = _firefox_time(int(row[4]) * 1_000_000)
                output.append(item)
            cursor.close()
            db.close()
        except Exception:
            pass
        finally:
            temp_db.unlink(missing_ok=True)

    return output
