"""Which host paths the global file download and archive routes may read.

``GET /api/file/download`` and ``GET /api/file/archive`` take an absolute path.
Without a limit they would serve any file the server user can read: the
config file, the encrypted settings and secrets stores, ``/proc/self/environ``
(which holds ``OH_SECRET_KEY`` and the session API keys), ``~/.ssh``. Both
routes are read access, so they only serve paths inside a workspace root:

- the default workspace (``Config.workspace_path``);
- the conversation worktree root (``Config.conversation_worktree_root``);
- every conversation's ``workspace.working_dir``;
- every saved workspace (``/api/workspaces``);
- any extra directory in ``Config.file_access_roots``.

Paths are resolved, symlinks included, before they are compared, so neither
``..`` nor a symlink can lead out of a root. A small set of protected paths
(the server's own state, credential directories in ``HOME``, ``/proc``,
``/sys``, ``/dev``) stays out of reach even when a root contains it, for
example a conversation whose working directory is ``HOME``. The filesystem
root itself is never a workspace root.

The file is opened without following a final symlink and checked again once
open, so swapping the path for a symlink after the check does not reach a file
outside the roots either.
"""

from __future__ import annotations

import os
import stat
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from openhands.agent_server.config import CONFIG_PATH_ENV, DEFAULT_CONFIG_PATH, Config
from openhands.agent_server.server_context import ServerContext
from openhands.sdk.errors import Forbidden, Invalid, NotFound
from openhands.sdk.logger import get_logger


logger = get_logger(__name__)

OUTSIDE_WORKSPACE = "Path is outside the workspace"
PROTECTED_PATH = "Path is not available for download"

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


def protected_paths(context: ServerContext) -> tuple[Path, ...]:
    config: Config = context.config
    home = Path(os.path.expanduser("~"))
    candidates: list[Path | str | None] = [
        *_SYSTEM_PROTECTED,
        _config_file_path(),
        config.conversations_path,
        config.bash_events_dir,
        context.stores.profile_dir,
        context.stores.workspace_dir,
        os.getenv("OH_PERSISTENCE_DIR"),
        *(home / name for name in _HOME_PROTECTED),
    ]
    return _unique(candidates)


def workspace_roots(context: ServerContext) -> tuple[Path, ...]:
    config: Config = context.config
    candidates: list[Path | str | None] = [
        config.workspace_path,
        config.conversation_worktree_root,
        *config.file_access_roots,
    ]
    service = context.conversation_service
    if service is not None:
        candidates.extend(service.workspace_dirs())
    try:
        saved = context.stores.workspaces.load()
    except (OSError, RuntimeError, ValueError) as e:  # Corrupt or unreadable.
        logger.warning("Saved workspaces unreadable for file access: %s", e)
        saved = None
    if saved is not None:
        candidates.extend(item.path for item in saved.workspaces)
    roots = _unique(candidates)
    # "/" as a root would make every path a workspace path; the protected set
    # still applies, but refuse to treat the filesystem root as a workspace.
    return tuple(root for root in roots if root != Path(root.anchor))


def file_access_policy(context: ServerContext) -> FileAccessPolicy:
    """The policy for the server's current config, conversations and stores."""
    return FileAccessPolicy(
        roots=workspace_roots(context), protected=protected_paths(context)
    )
