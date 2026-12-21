"""File store for a project's artifacts.

Artifacts are the files a project produces or is given that do not belong in
its source repositories: reports, images, exports, uploads. Each project keeps
its own files in one folder, ``<persistence_dir>/projects/<project id hex>/``
(see :func:`project_files_dir`): artifacts sit flat in its ``artifacts/``, with
a small JSON record per file in ``artifacts/.meta/`` saying who saved it, in
which version and channel, every earlier version in ``artifacts/.versions/``,
comments in ``comments/``, and other project files (such as project memory)
beside them. The project
records themselves stay in ``projects.json``.

Writes go to a temporary file first and are renamed into place, so a reader
never sees half a file. All methods are blocking; callers run them in a worker
thread.
"""

import hashlib
import json
import os
import re
import shutil
import stat
import threading
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, BinaryIO, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from openhands.agent_server.persistence.store import _file_lock
from openhands.agent_server.utils import utc_now
from openhands.sdk.utils.datetime import OpenHandsUUID


MAX_ARTIFACT_BYTES = 100 * 1024 * 1024
"""Largest artifact accepted, from an upload or a conversation's workspace."""

ArtifactSource = Literal["user", "agent"]

_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9._ ()+-]{0,198}[A-Za-z0-9_()+-])?")
# Device names Windows reserves, with or without an extension.
_RESERVED = re.compile(r"(?i)(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?")
_META_DIR = ".meta"
_VERSIONS_DIR = ".versions"
_CHUNK = 1024 * 1024


class ArtifactTooLarge(ValueError):
    pass


class ArtifactNameTaken(ValueError):
    """Another artifact's name differs from this one only in letter case."""


class ProjectArtifact(BaseModel):
    name: str
    size: int = Field(description="Size in bytes.")
    source: ArtifactSource = Field(
        description="`user` for an upload, `agent` for a file a conversation saved."
    )
    conversation_id: OpenHandsUUID | None = Field(
        default=None, description="The conversation that saved it, for `agent`."
    )
    version: int = Field(
        default=1,
        description=(
            "Counts saves that changed the bytes, from 1. Pass it back as "
            "`base_version` to save the next one."
        ),
    )
    by: str | None = Field(
        default=None,
        description=(
            "Who saved this version: a token subject (`member:<id>`) or "
            "`conversation:<id>`. Shown, never used to decide access."
        ),
    )
    by_name: str | None = Field(
        default=None, description="A display name for `by`, when one is known."
    )
    channel: str | None = Field(
        default=None, description="The channel the artifact is filed in, if any."
    )
    sha256: str | None = Field(default=None, description="Hash of the bytes.")
    created_at: datetime
    updated_at: datetime


class ArtifactConflict(Exception):
    """The artifact changed since the version the save was based on."""

    def __init__(self, current: ProjectArtifact | None):
        super().__init__("Artifact changed since that version")
        self.current = current


_ArtifactList = list[ProjectArtifact]


class ChannelGone(Exception):
    """The channel named for an artifact no longer exists."""


def _existing_channel(channel_exists: Callable[[str], str | None], name: str) -> str:
    found = channel_exists(name)
    if found is None:
        raise ChannelGone(name)
    return found


def _sha256(artifact: ProjectArtifact, path: Path) -> str | None:
    """The artifact's digest, read from its bytes when the record has none."""
    if artifact.sha256:
        return artifact.sha256
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(_CHUNK):
            digest.update(chunk)
    return digest.hexdigest()


def _link_or_copy(source: Path, target: Path) -> None:
    """Keep ``source``'s bytes at ``target`` without a second copy if possible."""
    target.unlink(missing_ok=True)
    try:
        os.link(source, target)
    except OSError:
        # Copy beside it and rename, so a reader never opens a partial copy.
        partial = target.with_name(f".{target.name}.{uuid.uuid4().hex}.tmp")
        try:
            shutil.copyfile(source, partial)
            os.replace(partial, target)
        finally:
            partial.unlink(missing_ok=True)


def valid_artifact_name(name: str) -> bool:
    """A flat file name of letters, digits, spaces and ``._()+-``.

    It starts with a letter or digit, does not end with a dot or space, and is
    not a device name Windows reserves.
    """
    return bool(_NAME.fullmatch(name)) and not _RESERVED.fullmatch(name)


_project_locks: dict[str, threading.Lock] = {}
_project_locks_guard = threading.Lock()


def project_files_dir(persistence_dir: Path, project_id: UUID) -> Path:
    """The folder that holds every file of one project."""
    return Path(persistence_dir) / "projects" / project_id.hex


@contextmanager
def project_files_lock(persistence_dir: Path, project_id: UUID) -> Iterator[None]:
    """Hold one project's files (artifacts, comments and memory) for a change.

    A thread lock for this process and a file lock for other server processes
    sharing the persistence folder, as :class:`FileProjectsStore` does. The
    lock file sits outside the project's folder so deleting the project does
    not remove a lock another process is waiting on.
    """
    lock_path = Path(persistence_dir) / "projects" / ".locks" / f"{project_id.hex}.lock"
    with _project_locks_guard:
        thread_lock = _project_locks.setdefault(str(lock_path), threading.Lock())
    with thread_lock, _file_lock(lock_path):
        yield


class _Keep:
    """Leave the artifact's channel as it is."""


KEEP_CHANNEL: Any = _Keep()


class ProjectArtifactStore:
    """A project's artifacts, each with every earlier version kept.

    The current file sits in ``artifacts/<name>`` with its record in
    ``artifacts/.meta/<name>.json``. A save that changes the bytes first moves
    the current file and record to ``artifacts/.versions/<name>/<n>`` and
    ``<n>.json``, so version ``n`` stays readable.
    """

    def __init__(self, persistence_dir: Path):
        self.persistence_dir = Path(persistence_dir)

    def _dir(self, project_id: UUID) -> Path:
        return project_files_dir(self.persistence_dir, project_id) / "artifacts"

    def _paths(self, project_id: UUID, name: str) -> tuple[Path, Path]:
        if not valid_artifact_name(name):
            raise ValueError(f"Invalid artifact name: {name!r}")
        base = self._dir(project_id)
        return base / name, base / _META_DIR / f"{name}.json"

    def _versions_dir(self, project_id: UUID, name: str) -> Path:
        return self._dir(project_id) / _VERSIONS_DIR / name

    def list(self, project_id: UUID) -> _ArtifactList:
        meta_dir = self._dir(project_id) / _META_DIR
        if not meta_dir.is_dir():
            return []
        artifacts = []
        for meta in meta_dir.glob("*.json"):
            artifact = self._read_meta(meta)
            if (
                artifact is not None
                and (self._dir(project_id) / artifact.name).is_file()
            ):
                artifacts.append(artifact)
        artifacts.sort(key=lambda a: a.updated_at, reverse=True)
        return artifacts

    def get(self, project_id: UUID, name: str) -> tuple[ProjectArtifact, Path] | None:
        path, meta = self._paths(project_id, name)
        artifact = self._read_meta(meta)
        if artifact is None or not path.is_file():
            return None
        return artifact, path

    def versions(self, project_id: UUID, name: str) -> _ArtifactList:
        """Every version of the artifact, newest first; empty if it is gone."""
        current = self.get(project_id, name)
        if current is None:
            return []
        older = [
            record
            for meta in self._versions_dir(project_id, name).glob("*.json")
            if (record := self._read_meta(meta)) is not None
        ]
        older.sort(key=lambda a: a.version, reverse=True)
        return [current[0], *older]

    def get_version(
        self, project_id: UUID, name: str, version: int
    ) -> tuple[ProjectArtifact, Path] | None:
        """One version's record and bytes, the current one included."""
        current = self.get(project_id, name)
        if current is None:
            return None
        folder = self._versions_dir(project_id, name)
        path = folder / str(version)
        if current[0].version == version:
            # The numbered copy never changes, so a response that opens the
            # file after a later save still sends this version's bytes. A
            # file saved before numbered copies existed gets one now, under
            # the lock a save takes, from the bytes that are this version.
            if not path.is_file():
                with project_files_lock(self.persistence_dir, project_id):
                    found = self.get(project_id, name)
                    if found is None:
                        return None
                    if found[0].version != version:
                        return self.get_version(project_id, name, version)
                    if not path.is_file():
                        folder.mkdir(parents=True, exist_ok=True)
                        _link_or_copy(found[1], path)
                    current = found
            return current[0], path
        record = self._read_meta(folder / f"{version}.json")
        if record is None or not path.is_file():
            return None
        return record, path

    def save(
        self,
        project_id: UUID,
        name: str,
        stream: BinaryIO,
        *,
        source: ArtifactSource,
        base_version: int | None,
        conversation_id: UUID | None = None,
        by: str | None = None,
        by_name: str | None = None,
        channel: str | None = KEEP_CHANNEL,
        channel_exists: Callable[[str], str | None] | None = None,
    ) -> ProjectArtifact:
        """Store ``stream`` as the next version of ``name``.

        ``base_version`` is the version the caller read; ``None`` means the
        artifact must not exist yet. Bytes equal to the current version make
        no new version (only ``channel`` is applied), whatever the base.
        ``channel`` left unset keeps the artifact's current channel.

        Raises:
            ArtifactConflict: The current version is not ``base_version``;
                nothing is stored.
            ArtifactTooLarge: The stream is over ``MAX_ARTIFACT_BYTES``;
                nothing is stored.
            ArtifactNameTaken: Another artifact's name differs only in case,
                which a case-insensitive filesystem would store as one file.
        """
        path, meta = self._paths(project_id, name)
        meta.parent.mkdir(parents=True, exist_ok=True)
        size = 0
        digest = hashlib.sha256()
        # Stream outside the lock; the check and the swap are serialized.
        with self._temp(path) as tmp:
            with open(tmp, "wb") as out:
                while chunk := stream.read(_CHUNK):
                    size += len(chunk)
                    if size > MAX_ARTIFACT_BYTES:
                        raise ArtifactTooLarge(name)
                    digest.update(chunk)
                    out.write(chunk)
            sha256 = digest.hexdigest()
            with project_files_lock(self.persistence_dir, project_id):
                folded = name.casefold()
                for other in meta.parent.glob("*.json"):
                    other_name = other.name[: -len(".json")]
                    if other_name != name and other_name.casefold() == folded:
                        raise ArtifactNameTaken(other_name)
                found = self.get(project_id, name)
                previous = found[0] if found else None
                if previous is not None and _sha256(previous, path) == sha256:
                    if channel is KEEP_CHANNEL or channel == previous.channel:
                        return previous
                    if isinstance(channel, str) and channel_exists is not None:
                        channel = _existing_channel(channel_exists, channel)
                    updated = previous.model_copy(update={"channel": channel})
                    self._write_meta(meta, updated)
                    return updated
                current_version = previous.version if previous else None
                if base_version != current_version:
                    raise ArtifactConflict(previous)
                if isinstance(channel, str) and channel_exists is not None:
                    # Checked under the lock that deleting a channel takes to
                    # clear it, so a deleted channel is never filed into.
                    channel = _existing_channel(channel_exists, channel)
                versions = self._versions_dir(project_id, name)
                versions.mkdir(parents=True, exist_ok=True)
                if previous is not None:
                    target = versions / str(previous.version)
                    if not target.is_file():
                        os.replace(path, target)
                    self._write_meta(versions / f"{previous.version}.json", previous)
                new_version = previous.version + 1 if previous else 1
                _link_or_copy(tmp, versions / str(new_version))
                os.replace(tmp, path)
                now = utc_now()
                artifact = ProjectArtifact(
                    name=name,
                    size=size,
                    source=source,
                    conversation_id=conversation_id,
                    version=new_version,
                    by=by,
                    by_name=by_name,
                    channel=(
                        (previous.channel if previous else None)
                        if channel is KEEP_CHANNEL
                        else channel
                    ),
                    sha256=sha256,
                    created_at=previous.created_at if previous else now,
                    updated_at=now,
                )
                self._write_meta(meta, artifact)
        return artifact

    def set_channel(
        self,
        project_id: UUID,
        name: str,
        channel: str | None,
        channel_exists: Callable[[str], str | None] | None = None,
    ) -> ProjectArtifact | None:
        """File the artifact in ``channel`` (``None`` takes it out of one).

        Not a new version: a channel says where to find the file, not what it
        holds. Returns ``None`` when there is no such artifact.
        """
        _, meta = self._paths(project_id, name)
        with project_files_lock(self.persistence_dir, project_id):
            found = self.get(project_id, name)
            if found is None:
                return None
            if channel is not None and channel_exists is not None:
                channel = _existing_channel(channel_exists, channel)
            updated = found[0].model_copy(update={"channel": channel})
            self._write_meta(meta, updated)
        return updated

    def clear_channel(self, project_id: UUID, channel: str) -> None:
        """Take every artifact of the project out of ``channel``."""
        folded = channel.casefold()
        with project_files_lock(self.persistence_dir, project_id):
            for artifact in self.list(project_id):
                if artifact.channel and artifact.channel.casefold() == folded:
                    _, meta = self._paths(project_id, artifact.name)
                    self._write_meta(
                        meta, artifact.model_copy(update={"channel": None})
                    )

    def delete(self, project_id: UUID, name: str) -> bool:
        """Delete the artifact with its versions and comments."""
        path, meta = self._paths(project_id, name)
        with project_files_lock(self.persistence_dir, project_id):
            existed = meta.exists() or path.exists()
            meta.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            versions = self._versions_dir(project_id, name)
            if versions.exists():
                shutil.rmtree(versions)
            comments_file(self.persistence_dir, project_id, name).unlink(
                missing_ok=True
            )
        return existed

    def delete_project(self, project_id: UUID) -> None:
        """Delete the project's whole folder: its artifacts and other files."""
        with project_files_lock(self.persistence_dir, project_id):
            folder = project_files_dir(self.persistence_dir, project_id)
            if folder.exists():
                shutil.rmtree(folder)

    def _write_meta(self, meta: Path, artifact: ProjectArtifact) -> None:
        meta.parent.mkdir(parents=True, exist_ok=True)
        with self._temp(meta) as meta_tmp:
            meta_tmp.write_text(artifact.model_dump_json())
            os.replace(meta_tmp, meta)

    @staticmethod
    def _read_meta(meta: Path) -> ProjectArtifact | None:
        try:
            return ProjectArtifact.model_validate(json.loads(meta.read_text()))
        except (OSError, ValueError):
            return None

    @staticmethod
    @contextmanager
    def _temp(target: Path) -> Iterator[Path]:
        tmp = target.with_name(f".{target.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            yield tmp
        finally:
            tmp.unlink(missing_ok=True)


def comments_file(persistence_dir: Path, project_id: UUID, name: str) -> Path:
    """Where the comments on one artifact are kept."""
    return project_files_dir(persistence_dir, project_id) / "comments" / f"{name}.json"


def open_workspace_file(working_dir: Path, path: str) -> BinaryIO:
    """Open a regular file inside ``working_dir`` for reading.

    The path is resolved (symlinks followed) and must stay inside the working
    directory. The file is opened without following a final symlink and
    without blocking, so swapping in a FIFO cannot stall the caller, and the
    opened file is checked again: it must be a regular file, and where the
    platform can say, still inside the working directory.

    Raises:
        ValueError: The path leaves the working directory or is not a
            regular file.
    """
    root = working_dir.resolve()
    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = root / candidate
    resolved = candidate.resolve()
    if not resolved.is_relative_to(root):
        raise ValueError("Path is outside the conversation's workspace")
    nonblock = getattr(os, "O_NONBLOCK", 0)
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | nonblock
    try:
        fd = os.open(resolved, flags)
    except OSError:
        raise ValueError("Path is not a file")
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Path is not a file")
        proc_link = Path(f"/proc/self/fd/{fd}")
        if proc_link.exists():
            opened = Path(os.readlink(proc_link))
            if not opened.is_relative_to(root):
                raise ValueError("Path is outside the conversation's workspace")
        if nonblock:
            # Opened without blocking on a FIFO; read the file normally. Only
            # where O_NONBLOCK exists: Windows cannot set it on a file.
            os.set_blocking(fd, True)
        return os.fdopen(fd, "rb")
    except BaseException:
        os.close(fd)
        raise
