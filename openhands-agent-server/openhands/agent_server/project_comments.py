"""Comments on a project's Markdown artifacts.

A comment is a record beside the artifact, never inside its Markdown: the file
stays the truth, and comments point into it by quoting text. A thread starts
with a comment that has no parent; replies name it as their parent. Only a
thread (its first comment) is resolved or reopened.

The comments on one artifact are one JSON file,
``<persistence_dir>/projects/<project id hex>/comments/<name>.json``, written
under the same project lock as the artifacts. Who wrote, resolved or reopened
something is recorded (``by``) and shown; it never decides who may do it:
every write member may reply to, resolve or reopen any thread.

All methods are blocking; callers run them in a worker thread.
"""

import json
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, Field

from openhands.agent_server.project_artifacts import (
    comments_file,
    project_files_lock,
)
from openhands.agent_server.utils import utc_now


MAX_COMMENT_CHARS = 20_000
MAX_QUOTE_CHARS = 2_000
MAX_CONTEXT_CHARS = 32
"""How much text around the quote an anchor keeps on each side."""

_MARKDOWN_SUFFIXES = (".md", ".markdown")


def takes_comments(name: str) -> bool:
    """Whether an artifact can be commented on: Markdown files, in stage 1."""
    return name.lower().endswith(_MARKDOWN_SUFFIXES)


class CommentAnchor(BaseModel):
    """Where a thread points: text as the viewer renders it, not Markdown.

    ``**bold** text`` is quoted as ``bold text``. ``prefix`` and ``suffix``
    are up to 32 characters around the quote, to find the right one when the
    quote appears more than once.
    """

    quote: str = Field(min_length=1, max_length=MAX_QUOTE_CHARS)
    prefix: str = Field(default="", max_length=MAX_CONTEXT_CHARS)
    suffix: str = Field(default="", max_length=MAX_CONTEXT_CHARS)


class ArtifactComment(BaseModel):
    id: str
    parent_id: str | None = Field(
        default=None, description="The thread's first comment; none for a thread."
    )
    version: int = Field(description="The artifact version the comment was made on.")
    anchor: CommentAnchor | None = Field(
        default=None,
        description="For a thread: the quoted text. None for a reply, or a "
        "thread about the whole file.",
    )
    body: str
    by: str | None = None
    by_name: str | None = None
    created_at: datetime
    resolved_at: datetime | None = None
    resolved_by: str | None = None
    resolved_by_name: str | None = None


class CommentNotFound(LookupError):
    pass


_CommentList = list[ArtifactComment]


class _CommentsFile(BaseModel):
    comments: list[ArtifactComment] = Field(default_factory=list)


class ProjectCommentStore:
    def __init__(self, persistence_dir: Path):
        self.persistence_dir = Path(persistence_dir)

    def list(self, project_id: UUID, name: str) -> _CommentList:
        """Every comment on the artifact, oldest first."""
        return self._read(comments_file(self.persistence_dir, project_id, name))

    def add(
        self,
        project_id: UUID,
        name: str,
        *,
        body: str,
        version: int,
        parent_id: str | None = None,
        anchor: CommentAnchor | None = None,
        by: str | None = None,
        by_name: str | None = None,
    ) -> ArtifactComment:
        """Start a thread, or reply to one when ``parent_id`` is given.

        A reply to a reply joins the same thread; a reply carries no anchor.

        Raises:
            CommentNotFound: ``parent_id`` names no comment on this artifact.
        """
        path = comments_file(self.persistence_dir, project_id, name)
        with project_files_lock(self.persistence_dir, project_id):
            comments = self._read(path)
            if parent_id is not None:
                parent = _find(comments, parent_id)
                parent_id = parent.parent_id or parent.id
                anchor = None
            comment = ArtifactComment(
                id=uuid.uuid4().hex[:12],
                parent_id=parent_id,
                version=version,
                anchor=anchor,
                body=body,
                by=by,
                by_name=by_name,
                created_at=utc_now(),
            )
            self._write(path, [*comments, comment])
        return comment

    def set_resolved(
        self,
        project_id: UUID,
        name: str,
        comment_id: str,
        resolved: bool,
        *,
        by: str | None = None,
        by_name: str | None = None,
    ) -> ArtifactComment:
        """Resolve or reopen the thread ``comment_id`` belongs to.

        Returns the thread's first comment. Reopening clears who resolved it.

        Raises:
            CommentNotFound: No such comment on this artifact.
        """
        path = comments_file(self.persistence_dir, project_id, name)
        with project_files_lock(self.persistence_dir, project_id):
            comments = self._read(path)
            found = _find(comments, comment_id)
            root_id = found.parent_id or found.id
            update = (
                {
                    "resolved_at": utc_now(),
                    "resolved_by": by,
                    "resolved_by_name": by_name,
                }
                if resolved
                else {
                    "resolved_at": None,
                    "resolved_by": None,
                    "resolved_by_name": None,
                }
            )
            updated = [
                c.model_copy(update=update) if c.id == root_id else c for c in comments
            ]
            self._write(path, updated)
        return _find(updated, root_id)

    @staticmethod
    def _read(path: Path) -> _CommentList:
        try:
            return _CommentsFile.model_validate(json.loads(path.read_text())).comments
        except FileNotFoundError:
            return []

    @staticmethod
    def _write(path: Path, comments: _CommentList) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
        try:
            tmp.write_text(_CommentsFile(comments=comments).model_dump_json())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def _find(comments: _CommentList, comment_id: str) -> ArtifactComment:
    for comment in comments:
        if comment.id == comment_id:
            return comment
    raise CommentNotFound(comment_id)


# Inline Markdown that the viewer does not show as text: emphasis and code
# markers, link and image syntax, heading and list markers.
_LINK = re.compile(r"!?\[([^\]]*)\]\([^)]*\)")
# An underscore between word characters is text (``order_id``), not emphasis.
_MARKERS = re.compile(r"[*`~]+|(?<!\w)_+|_+(?!\w)")
_LINE_START = re.compile(
    r"(?m)^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+(?:\[[ xX]\]\s+)?|\d+[.)]\s+)"
)
_TABLE_PIPES = re.compile(r"\s*\|\s*")
_SPACE = re.compile(r"\s+")


_FENCED = re.compile(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n(.*?)^ {0,3}\1[`~]*[ \t]*$")
_INLINE_CODE = re.compile(r"(?<!`)(`+)(?!`)(.+?)(?<!`)\1(?!`)", re.S)
_HELD = re.compile("\x00(\\d+)\x00")


def plain_text(markdown: str) -> str:
    """Markdown with its inline markers removed, whitespace folded to spaces.

    Code is kept as written: the viewer shows it literally, underscores and
    asterisks included. Close enough to what the viewer renders to tell
    whether a quoted passage is still in a document; it is not a Markdown
    renderer.
    """
    held: list[str] = []

    def hold(text: str) -> str:
        held.append(text)
        return f"\x00{len(held) - 1}\x00"

    text = markdown.replace("\r\n", "\n").replace("\r", "\n")
    text = _FENCED.sub(lambda m: hold(m.group(2)), text)
    text = _INLINE_CODE.sub(lambda m: hold(m.group(2)), text)
    text = _LINK.sub(r"\1", text)
    text = _LINE_START.sub("", text)
    text = _MARKERS.sub("", text)
    text = _TABLE_PIPES.sub(" ", text)
    text = _HELD.sub(lambda m: held[int(m.group(1))], text)
    return _SPACE.sub(" ", text).strip()


def quote_found(quote: str, plain: str) -> bool:
    """Whether ``quote`` (rendered text, so literal) is in ``plain``.

    See :func:`plain_text`.
    """
    needle = _SPACE.sub(" ", quote).strip()
    return bool(needle) and needle in plain
