"""The instance's channels: names that group artifacts across projects.

A channel is only a name, such as "marketing" or "documents". It has no other
properties, no members and no owner. Each artifact names at most one channel
in its own record (``ProjectArtifact.channel``); this module keeps the list of
names, so a channel exists before anything is filed in it, in
``<persistence_dir>/channels.json``.

All methods are blocking; callers run them in a worker thread.
"""

import json
import os
import re
import threading
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel, Field

from openhands.agent_server.persistence.store import _file_lock


MAX_CHANNEL_NAME = 48
_NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9 _-]{0,46}[A-Za-z0-9_-])?")

_guard = threading.Lock()


def valid_channel_name(name: str) -> bool:
    """1 to 48 letters, digits, spaces, ``-`` and ``_``, starting with a
    letter or digit and not ending with a space."""
    return bool(_NAME.fullmatch(name))


class ChannelExists(ValueError):
    """A channel of that name, ignoring letter case, already exists."""


_Names = list[str]


class _ChannelsFile(BaseModel):
    channels: list[str] = Field(default_factory=list)


class ChannelStore:
    def __init__(self, persistence_dir: Path):
        self.path = Path(persistence_dir) / "channels.json"

    def list(self) -> _Names:
        """Every channel name, as typed, sorted ignoring case."""
        return sorted(self._read(), key=str.casefold)

    def find(self, name: str) -> str | None:
        """The channel ``name`` names, ignoring letter case, as it was typed."""
        folded = name.strip().casefold()
        return next((c for c in self._read() if c.casefold() == folded), None)

    def create(self, name: str) -> str:
        """Add a channel. Raises :class:`ChannelExists` for a taken name."""
        if not valid_channel_name(name):
            raise ValueError(f"Invalid channel name: {name!r}")
        with self._locked():
            channels = self._read()
            if any(c.casefold() == name.casefold() for c in channels):
                raise ChannelExists(name)
            self._write([*channels, name])
        return name

    def delete(self, name: str) -> str | None:
        """Remove a channel; returns the name removed, or ``None``.

        Clearing the name from artifacts is the caller's job: they live in
        each project's files, under that project's lock.
        """
        with self._locked():
            channels = self._read()
            found = next((c for c in channels if c.casefold() == name.casefold()), None)
            if found is not None:
                self._write([c for c in channels if c != found])
        return found

    @contextmanager
    def _locked(self) -> Iterator[None]:
        with _guard, _file_lock(self.path.with_name(".channels.lock")):
            yield

    def _read(self) -> _Names:
        try:
            return _ChannelsFile.model_validate(
                json.loads(self.path.read_text())
            ).channels
        except FileNotFoundError:
            return []

    def _write(self, channels: _Names) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(f".channels.{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(_ChannelsFile(channels=channels).model_dump_json())
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)
