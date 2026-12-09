"""The workspace roots: where conversations run and what file routes serve.

A conversation may only be started with a working directory inside a
workspace root, and the routes that serve files from the host read only
inside one:

- ``GET /api/file/download`` and ``GET /api/file/archive``;
- the static workspace server, ``GET /api/conversations/{id}/workspace/...``;
- the conversation-scoped ``/api/conversations/{id}/file/...`` routes, which
  reuse the two global handlers.

There is one root, ``Config.workspace_root`` (default ``workspace``). The
default conversation folder (``workspace_path``) and the worktree root must be
inside it, or the server refuses to start. The one exception is the server
inside a docker runtime container (``container_worktree_root``): its git
worktrees keep their host paths, so its worktree root is a second root. The
filesystem root is never a root. Without the limit a reader could fetch any
file the server user can read: the config file, the settings and secrets
stores, ``/proc/self/environ`` (``OH_SECRET_KEY`` and the session API keys),
``~/.ssh``; and a conversation started in ``/var/lib/openhands`` or ``HOME``
would publish that directory through the workspace route.

Paths are resolved, symlinks included, before they are compared, so neither
``..`` nor a symlink can lead out of a root. A small set of protected paths
(the server's own state, credential directories in ``HOME``, ``/proc``,
``/sys``, ``/dev``) stays out of reach even when a root contains it, and no
conversation can run inside one.

A served file is opened without following a final symlink and checked again
once open, and the response reads that descriptor, so swapping the path for a
symlink after the check does not reach a file outside the roots either.
"""

from __future__ import annotations

import contextlib
import mimetypes
import os
import stat
from collections.abc import Iterable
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
    """The resolved roots a read may reach, and what stays out of reach."""

    roots: tuple[Path, ...]
    protected: tuple[Path, ...]

    def check(self, path: Path) -> Path:
        """``path`` resolved, or 403 when it is outside the roots or protected.

        Relative paths are a 400. The check does not need the path to exist,
        so a caller outside the roots cannot probe which files exist there.
        """
        if not path.is_absolute():
            raise Invalid("Path must be absolute")
        resolved = _resolve(path)
        if not any(resolved.is_relative_to(root) for root in self.roots):
            raise Forbidden(OUTSIDE_WORKSPACE)
        if any(resolved.is_relative_to(p) for p in self.protected):
            raise Forbidden(PROTECTED_PATH)
        return resolved

    def check_directory_tree(self, directory: Path) -> None:
        """403 when ``directory`` contains a protected path.

        An archive packs everything below the directory, so it must not hold
        the server's state or a credential directory either.
        """
        for protected in self.protected:
            if protected != directory and protected.is_relative_to(directory):
                raise Forbidden(PROTECTED_PATH)

    def is_allowed(self, path: Path) -> bool:
        """Whether an already resolved ``path`` passes :meth:`check`."""
        return any(path.is_relative_to(root) for root in self.roots) and not any(
            path.is_relative_to(p) for p in self.protected
        )

    def check_working_dir(self, working_dir: str | Path) -> Path:
        """``working_dir`` resolved, or 400 when a conversation may not run there.

        A conversation's working directory is served by the workspace route
        and is where its agent reads and writes, so it must be inside a root
        (the root itself included) and not inside a protected path.
        """
        path = Path(working_dir)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            resolved = path.resolve()
        except (OSError, RuntimeError):
            raise Invalid(WORKING_DIR_OUTSIDE)
        if not any(resolved.is_relative_to(root) for root in self.roots):
            roots = ", ".join(str(root) for root in self.roots) or "none configured"
            raise Invalid(f"{WORKING_DIR_OUTSIDE} ({roots}): {resolved}")
        if any(resolved.is_relative_to(p) for p in self.protected):
            raise Invalid(f"{WORKING_DIR_PROTECTED}: {resolved}")
        return resolved

    def open_file(self, path: Path) -> tuple[int, Path]:
        """Open a regular file inside the roots; the descriptor and its path.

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
            proc_link = Path(f"/proc/self/fd/{fd}")
            if proc_link.exists():
                opened = Path(os.readlink(proc_link))
                if not self.is_allowed(opened):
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


def _unique(paths: Iterable[Path | str | None]) -> tuple[Path, ...]:
    seen: dict[Path, None] = {}
    for raw in paths:
        if raw is None or str(raw) == "":
            continue
        path = Path(raw)
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            seen.setdefault(path.resolve(), None)
        except (OSError, RuntimeError):
            continue
    return tuple(seen)


def _config_file_path() -> Path:
    return Path(os.getenv(CONFIG_PATH_ENV, DEFAULT_CONFIG_PATH))


def protected_paths(config: Config, stores: ServerStores) -> tuple[Path, ...]:
    home = Path(os.path.expanduser("~"))
    candidates: list[Path | str | None] = [
        *_SYSTEM_PROTECTED,
        _config_file_path(),
        config.conversations_path,
        config.bash_events_dir,
        stores.profile_dir,
        stores.workspace_dir,
        os.getenv("OH_PERSISTENCE_DIR"),
        *(home / name for name in _HOME_PROTECTED),
    ]
    return _unique(candidates)


def workspace_roots(config: Config) -> tuple[Path, ...]:
    roots = _unique(
        [
            config.workspace_root,
            # Only inside a docker runtime container, where worktrees keep
            # their host paths.
            config.conversation_worktree_root
            if config.container_worktree_root
            else None,
        ]
    )
    # "/" as a root would make every path a workspace path.
    return tuple(root for root in roots if root != Path(root.anchor))


def workspace_policy(config: Config, stores: ServerStores) -> FileAccessPolicy:
    """The roots and protected paths for ``config`` and its stores."""
    return FileAccessPolicy(
        roots=workspace_roots(config), protected=protected_paths(config, stores)
    )


def file_access_policy(context: ServerContext) -> FileAccessPolicy:
    """The policy for the server's current config."""
    return workspace_policy(context.config, context.stores)


class OpenFileResponse(FileResponse):
    """Serve a file opened (and checked) by :meth:`FileAccessPolicy.open_file`.

    On Linux the body is read through ``/proc/self/fd/<fd>``, the very file
    that was checked, so replacing the path afterwards changes nothing. The
    descriptor is closed once the response has been sent. ``attachment``
    False serves the file inline with a media type guessed from its name.
    """

    def __init__(
        self, fd: int, path: Path, *, attachment: bool = True, **kwargs: Any
    ) -> None:
        proc_path = Path(f"/proc/self/fd/{fd}")
        if attachment:
            kwargs.setdefault("filename", path.name)
        else:
            kwargs.setdefault("media_type", guess_media_type(path))
        super().__init__(
            path=proc_path if proc_path.exists() else path,
            stat_result=os.fstat(fd),
            **kwargs,
        )
        self._fd: int | None = fd

    def _close(self) -> None:
        fd, self._fd = self._fd, None
        if fd is not None:
            with contextlib.suppress(OSError):
                os.close(fd)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        try:
            await super().__call__(scope, receive, send)
        finally:
            self._close()

    def __del__(self) -> None:
        self._close()


def guess_media_type(path: Path) -> str:
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"
