import argparse
import shlex
from dataclasses import dataclass
from typing import List, Optional

__all__ = ["BrowserCommandOptions", "parse_browser_command"]


@dataclass(frozen=True)
class BrowserCommandOptions:
    """Parsed arguments for @get-* browser extraction commands."""

    base_command: str
    browsers: List[str]
    output: Optional[str]
    additional_paths: List[str]

    def to_client_command(self, override_base: Optional[str] = None) -> str:
        """Serialize command and client-relevant flags (excluding --output)."""
        parts: List[str] = [override_base or self.base_command]
        if self.browsers:
            parts.extend(["--browsers", ",".join(self.browsers)])
        if self.additional_paths:
            parts.append("--additional-paths")
            parts.extend(shlex.quote(p) for p in self.additional_paths)
        return " ".join(parts)


class _NonExitingArgumentParser(argparse.ArgumentParser):
    def error(self, message: str) -> None:  # type: ignore[override]
        raise ValueError(message)


def _build_parser() -> _NonExitingArgumentParser:
    parser = _NonExitingArgumentParser(add_help=False, exit_on_error=False)
    parser.add_argument("base_command")
    parser.add_argument(
        "--browsers",
        "--browser",
        "-brws",
        dest="browsers",
        action="append",
        default=[],
    )
    parser.add_argument("--output", "-out", dest="output", default=None)
    parser.add_argument(
        "--additional-paths",
        "--additional-path",
        dest="additional_paths",
        nargs="+",
        action="append",
        default=[],
    )
    return parser


def parse_browser_command(command: str) -> BrowserCommandOptions:
    """Parse a browser payload command and its optional flags."""
    tokens = shlex.split(command.strip())
    if not tokens:
        raise ValueError("Empty browser command.")

    parser = _build_parser()
    ns, unknown = parser.parse_known_args(tokens)
    if unknown:
        raise ValueError(f"Unrecognized arguments: {' '.join(unknown)}")

    browsers: List[str] = []
    for entry in ns.browsers:
        for item in str(entry).split(","):
            cleaned = item.strip()
            if cleaned:
                browsers.append(cleaned)

    additional_paths: List[str] = []
    for group in ns.additional_paths:
        for entry in group:
            for item in str(entry).split(","):
                cleaned = item.strip()
                if cleaned:
                    additional_paths.append(cleaned)

    return BrowserCommandOptions(
        base_command=str(ns.base_command),
        browsers=browsers,
        output=str(ns.output).strip() if ns.output else None,
        additional_paths=additional_paths,
    )
