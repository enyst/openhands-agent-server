"""Authorize file downloads, previews and new conversations under one root.

The workspace root (``workspace_root``, default ``workspace``) holds the
default project and the conversation worktrees. Files are served only from
inside it, and a new conversation must start inside it. Protected paths stay
private even when they are inside the root.
"""

from __future__ import annotations

import mimetypes
import os
import shutil
import stat
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from fastapi.responses import FileResponse
from starlette.types import Receive, Scope, Send

from openhands.agent_server.config import CONFIG_PATH_ENV, DEFAULT_CONFIG_PATH, Config
from openhands.sdk.errors import Forbidden, Invalid, NotFound
from openhands.sdk.logger import get_logger


if TYPE_CHECKING:
    from openhands.agent_server.persistence import ServerStores
    from openhands.agent_server.server_context import ServerContext


logger = get_logger(__name__)

OUTSIDE_WORKSPACE = "Path is outside the workspace"
PROTECTED_PATH = "Path is not available for download"
WORKING_DIR_OUTSIDE = (
    "The conversation's working directory must be inside the workspace root"
)
WORKING_DIR_PROTECTED = "The conversation's working directory is a protected path"

# System trees that expose process state (``/proc/self/environ``), kernel
# knobs and devices. Never a workspace's content.
_SYSTEM_PROTECTED = ("/proc", "/sys", "/dev")

# Credentials that commonly live in ``HOME``. They matter when a workspace is
# ``HOME`` itself or one of its ancestors.
_HOME_PROTECTED = (
    ".ssh",
    ".gnupg",
    ".aws",
    ".azure",
    ".kube",
    ".docker",
    ".netrc",
    ".git-credentials",
    ".config/gh",
    ".config/gcloud",
    ".openhands",
)


@dataclass(frozen=True)
class FileAccessPolicy:
    """Resolved serving root and protected paths."""

    root: Path
    protected: tuple[Path, ...]

    @classmethod
    def from_config(cls, config: Config, stores: ServerStores) -> FileAccessPolicy:
        return cls(
            root=_resolve(config.workspace_root),
            protected=protected_paths(config, stores),
        )

    def check(self, path: Path) -> Path:
        """``path`` resolved, or 403 when it is outside the root or protected.

        Relative paths are a 400. The check does not need the path to exist,
        so a caller outside the root cannot probe which files exist there.
        """
        if not path.is_absolute():
            raise Invalid("Path must be absolute")
        return self.check_resolved(_resolve(path))

    def check_resolved(self, resolved: Path) -> Path:
        """Authorize a canonical path, including the path of an open descriptor."""
        if self.root == Path(self.root.anchor) or not resolved.is_relative_to(
            self.root
        ):
            raise Forbidden(OUTSIDE_WORKSPACE)
        if any(resolved.is_relative_to(p) for p in self.protected):
            raise Forbidden(PROTECTED_PATH)
        return resolved

    def check_working_dir(self, working_dir: str | Path) -> Path:
        """``working_dir`` resolved, or 400 when a new conversation may not run there.

        The agent reads and writes in its working directory and the workspace
        route serves it, so it must be inside the root (the root itself
        included) and not inside a protected path.
        """
        path = Path(working_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError):
            raise Invalid(WORKING_DIR_OUTSIDE)
        if self.root == Path(self.root.anchor) or not resolved.is_relative_to(
            self.root
        ):
            raise Invalid(f"{WORKING_DIR_OUTSIDE} ({self.root}): {resolved}")
        if any(resolved.is_relative_to(p) for p in self.protected):
            raise Invalid(f"{WORKING_DIR_PROTECTED}: {resolved}")
        return resolved

    def check_directory_tree(self, directory: Path) -> None:
        """403 when ``directory`` contains a protected path.

        An entire Docker workspace mount can be served only when no protected
        directory is nested inside it.
        """
        for protected in self.protected:
            if protected != directory and protected.is_relative_to(directory):
                raise Forbidden(PROTECTED_PATH)

    def open_file(self, path: Path) -> tuple[int, Path]:
        """Open a regular file inside the root; the descriptor and its path.

        The final component is opened without following a symlink and without
        blocking (a FIFO cannot stall the server), and the opened file is
        checked again where the platform can say where it lives. The caller
        owns the descriptor.
        """
        resolved = self.check(path)
        nonblock = getattr(os, "O_NONBLOCK", 0)
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | nonblock
        try:
            fd = os.open(resolved, flags)
        except FileNotFoundError:
            raise NotFound("File not found")
        except IsADirectoryError:
            raise Invalid("Path is not a file")
        except OSError as e:
            # ELOOP: the final component became a symlink after the check.
            logger.info("Refusing to open %s: %s", resolved, e)
            raise Forbidden(OUTSIDE_WORKSPACE)
        try:
            mode = os.fstat(fd).st_mode
            if stat.S_ISDIR(mode):
                raise Invalid("Path is not a file")
            if not stat.S_ISREG(mode):
                raise Invalid("Path is not a regular file")
            if sys.platform == "darwin":
                import fcntl

                name = fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024))
                self.check_resolved(Path(os.fsdecode(name.split(b"\0", 1)[0])))
            elif os.name == "posix" and Path("/proc/self/fd").is_dir():
                self.check_resolved(Path(os.readlink(f"/proc/self/fd/{fd}")))
            elif not os.path.samestat(os.fstat(fd), self.check(resolved).stat()):
                raise Forbidden(OUTSIDE_WORKSPACE)
            if nonblock:
                os.set_blocking(fd, True)
            return fd, resolved
        except BaseException:
            os.close(fd)
            raise


def _resolve(path: Path) -> Path:
    try:
        return path.resolve()
    except (OSError, RuntimeError):
        # A symlink loop: where it leads cannot be known, so refuse it.
        raise Forbidden(OUTSIDE_WORKSPACE)


def protected_paths(config: Config, stores: ServerStores) -> tuple[Path, ...]:
    home = Path.home()
    candidates = [
        *_SYSTEM_PROTECTED,
        os.getenv(CONFIG_PATH_ENV, DEFAULT_CONFIG_PATH),
        config.conversations_path,
        config.bash_events_dir,
        stores.profile_dir,
        stores.workspace_dir,
        os.getenv("OH_PERSISTENCE_DIR"),
        *(home / name for name in _HOME_PROTECTED),
    ]
    return tuple(_resolve(Path(path)) for path in candidates if path)


async def disable_workspace_archive() -> None:
    """Keep bulk workspace exports unavailable on the Experimental server."""
    raise Forbidden("Workspace archives are disabled in Experimental")


def file_access_policy(context: ServerContext) -> FileAccessPolicy:
    return FileAccessPolicy.from_config(context.config, context.stores)


def _descriptor_path(fd: int) -> Path | None:
    if os.name == "posix":
        directory = Path("/dev/fd" if sys.platform == "darwin" else "/proc/self/fd")
        if directory.is_dir():
            return directory / str(fd)
    return None


class OpenFileResponse(FileResponse):
    """Serve the checked descriptor, keeping FileResponse's HTTP range support."""

    def __init__(
        self, fd: int, path: Path, *, attachment: bool = True, **kwargs: Any
    ) -> None:
        self._file = os.fdopen(fd, "rb")
        self._snapshot: tempfile.TemporaryDirectory[str] | None = None
        response_path = _descriptor_path(fd)
        stat_result = os.fstat(fd)
        if response_path is None:
            # FileResponse needs a pathname. Take a private snapshot from the
            # checked handle on systems without descriptor paths (e.g. Windows).
            self._snapshot = tempfile.TemporaryDirectory()
            response_path = Path(self._snapshot.name) / "content"
            with response_path.open("wb") as copy:
                shutil.copyfileobj(self._file, copy)
            os.utime(
                response_path, ns=(stat_result.st_atime_ns, stat_result.st_mtime_ns)
            )
            stat_result = response_path.stat()
        if attachment:
            kwargs.setdefault("filename", path.name)
        else:
            kwargs.setdefault(
                "media_type",
                mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            )
        super().__init__(path=response_path, stat_result=stat_result, **kwargs)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        # A separate ASGI file sender cannot reopen this process's descriptor.
        extensions = scope.get("extensions", {})
        if "http.response.pathsend" in extensions:
            scope = {
                **scope,
                "extensions": {
                    k: v for k, v in extensions.items() if k != "http.response.pathsend"
                },
            }
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._file.close()
            if self._snapshot is not None:
                self._snapshot.cleanup()
