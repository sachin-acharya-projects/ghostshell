from __future__ import annotations

import os
import platform
import sys
import threading
from typing import Any, Callable, Optional

from ..config.settings import settings

__all__ = ["PtyBridge"]

_IS_WINDOWS = platform.system() == "Windows"
_READ_SIZE = 1024

if not _IS_WINDOWS:
    import fcntl
    import pty
    import select
    import signal
    import struct
    import termios


class PtyBridge:
    """Manages a persistent PTY subprocess (bash / cmd.exe) and streams I/O."""

    def __init__(self, shell: Optional[str] = None) -> None:
        self._shell = shell or self._default_shell()
        self._running = False
        self._output_thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable[[bytes], None]] = None
        self._exit_callback: Optional[Callable[[], None]] = None

        # Platform-specific state
        self._master_fd: Any = -1  # Linux/macOS PTY master fd
        self._pid: Any = -1  # forked child PID
        self._winpty: Any = None  # pywinpty handle (Windows)

    # Public API
    def start(
        self,
        output_callback: Callable[[bytes], None],
        exit_callback: Optional[Callable[[], None]] = None,
    ) -> None:
        """Spawn the shell and begin streaming output to *output_callback*."""
        if self._running:
            return
        self._callback = output_callback
        self._exit_callback = exit_callback
        self._running = True

        if _IS_WINDOWS:
            self._start_windows()
        else:
            self._start_unix()

        self._output_thread = threading.Thread(
            target=self._read_loop, daemon=True, name="pty-reader"
        )
        self._output_thread.start()

    def write(self, data: bytes) -> None:
        """Write raw bytes to the PTY master (= stdin of the shell)."""
        if not self._running:
            return
        if _IS_WINDOWS:
            self._write_windows(data)
        else:
            self._write_unix(data)

    def resize(self, rows: int, cols: int) -> None:
        """Forward a terminal resize signal to the PTY."""
        if not self._running:
            return
        if _IS_WINDOWS:
            self._resize_windows(rows, cols)
        else:
            self._resize_unix(rows, cols)

    def stop(self) -> None:
        """Terminate the shell and clean up."""
        self._running = False
        if _IS_WINDOWS:
            self._stop_windows()
        else:
            self._stop_unix()

    def is_running(self) -> bool:
        return self._running

    # Unix implementation
    def _start_unix(self) -> None:
        pid, master_fd = pty.fork()
        if pid == 0:
            # Child: exec the shell
            os.execvp(self._shell, [self._shell])
            sys.exit(1)  # unreachable, but satisfy type checker
        self._pid = pid
        self._master_fd = master_fd

    def _write_unix(self, data: bytes) -> None:
        if self._master_fd >= 0:
            try:
                os.write(self._master_fd, data)
            except OSError:
                self._running = False

    def _resize_unix(self, rows: int, cols: int) -> None:
        if self._master_fd < 0:
            return
        winsize = struct.pack("HHHH", rows, cols, 0, 0)
        try:
            fcntl.ioctl(self._master_fd, termios.TIOCSWINSZ, winsize)
        except OSError:
            pass

    def _read_loop_unix(self) -> None:
        while self._running and self._master_fd >= 0:
            try:
                r, _, _ = select.select([self._master_fd], [], [], 0.05)
                if r:
                    data = os.read(self._master_fd, _READ_SIZE)
                    cb = self._callback
                    if data and cb is not None:
                        cb(data)
                    elif not data:
                        break
            except OSError:
                break
        self._running = False
        if self._exit_callback is not None:
            self._exit_callback()

    def _stop_unix(self) -> None:
        if self._pid >= 0:
            try:
                os.kill(self._pid, signal.SIGTERM)
                os.waitpid(self._pid, 0)
            except ChildProcessError:
                pass
            self._pid = -1

        if self._master_fd >= 0:
            try:
                os.close(self._master_fd)
            except OSError:
                pass
            self._master_fd = -1

    # Windows implementation (pywinpty)
    def _start_windows(self) -> None:
        try:
            from winpty import PtyProcess  # type: ignore[import-untyped]

            ts = os.get_terminal_size()
            self._winpty = PtyProcess.spawn(
                self._shell, dimensions=(ts.lines, ts.columns)
            )
        except ImportError:
            raise RuntimeError(
                "pywinpty is required for PTY support on Windows. "
                "Install it with: pip install pywinpty"
            )

    def _write_windows(self, data: bytes) -> None:
        if self._winpty is not None:
            try:
                self._winpty.write(data.decode("utf-8", errors="replace"))  # type: ignore[union-attr]
            except EOFError:
                self._running = False

    def _resize_windows(self, rows: int, cols: int) -> None:
        if self._winpty is not None:
            try:
                self._winpty.setwinsize(rows, cols)  # type: ignore[union-attr]
            except OSError:
                pass

    def _read_loop_windows(self) -> None:
        while self._running and self._winpty is not None:
            try:
                chunk = self._winpty.read(_READ_SIZE)  # type: ignore[union-attr]
                cb = self._callback
                if chunk and cb is not None:
                    cb(chunk.encode("utf-8", errors="replace"))
            except EOFError:
                break
        self._running = False
        if self._exit_callback is not None:
            self._exit_callback()

    def _stop_windows(self) -> None:
        if self._winpty is not None:
            try:
                self._winpty.terminate()  # type: ignore[union-attr]
            except Exception:
                pass
        self._winpty = None

    # Internal
    def _read_loop(self) -> None:
        if _IS_WINDOWS:
            self._read_loop_windows()
        else:
            self._read_loop_unix()

    @staticmethod
    def _default_shell() -> str:
        if settings.pty_shell and settings.pty_shell.lower() != "default":
            return settings.pty_shell

        if _IS_WINDOWS:
            return os.environ.get("COMSPEC", "cmd.exe")
        return os.environ.get("SHELL", "/bin/bash")
