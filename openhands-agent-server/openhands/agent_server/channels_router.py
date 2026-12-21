"""HTTP endpoints for channels: names that group artifacts across projects.

A channel is a name and nothing else, like a department's shelf of
documents. An artifact always belongs to its project and is filed in at most
one channel. Read members see every channel; write members create and delete
them and file artifacts (``PUT /projects/{id}/artifacts/{name}/channel``).
Channels come with Projects, so these routes answer 404 while it is off.
"""

import asyncio
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from openhands.agent_server.access import reads
from openhands.agent_server.dependencies import get_stores
from openhands.agent_server.persistence import ServerStores
from openhands.agent_server.project_artifacts import (
    ProjectArtifact,
    ProjectArtifactStore,
)
from openhands.agent_server.project_channels import (
    MAX_CHANNEL_NAME,
    ChannelExists,
    ChannelStore,
    valid_channel_name,
)
from openhands.agent_server.projects_router import (
    DeleteResponse,
    _load,
    _require_projects,
)
from openhands.sdk.errors import Conflict, Invalid, NotFound
from openhands.sdk.utils.datetime import OpenHandsUUID


channels_router = APIRouter(
    prefix="/channels",
    tags=["Channels"],
    dependencies=[Depends(_require_projects)],
    # Experimental, like Projects: out of the OpenAPI schema.
    include_in_schema=False,
)

_Stores = Annotated[ServerStores, Depends(get_stores)]


class Channel(BaseModel):
    name: str
    artifact_count: int = 0


class ChannelsResponse(BaseModel):
    channels: list[Channel] = Field(
        default_factory=list, description="Sorted by name, ignoring case."
    )


class CreateChannelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_CHANNEL_NAME)


class ChannelArtifact(ProjectArtifact):
    project_id: OpenHandsUUID
    project_name: str
    project_archived_at: datetime | None = None


class ChannelArtifactsResponse(BaseModel):
    channel: str
    artifacts: list[ChannelArtifact] = Field(
        default_factory=list, description="Newest-updated first."
    )


def _channel_store(stores: ServerStores) -> ChannelStore:
    return ChannelStore(stores.projects.persistence_dir)


def _artifact_store(stores: ServerStores) -> ProjectArtifactStore:
    return ProjectArtifactStore(stores.projects.persistence_dir)


async def _filed(stores: ServerStores) -> list[ChannelArtifact]:
    """Every artifact of every project that is filed in some channel."""
    persisted = await _load(stores.projects)
    artifacts = _artifact_store(stores)

    def collect() -> list[ChannelArtifact]:
        filed = []
        for project in persisted.projects:
            for artifact in artifacts.list(project.id):
                if artifact.channel:
                    filed.append(
                        ChannelArtifact(
                            **artifact.model_dump(),
                            project_id=project.id,
                            project_name=project.name,
                            project_archived_at=project.archived_at,
                        )
                    )
        return filed

    return await asyncio.to_thread(collect)


@channels_router.get("", response_model=ChannelsResponse)
@reads
async def list_channels(stores: _Stores) -> ChannelsResponse:
    """Every channel, with how many artifacts are filed in it."""
    names = await asyncio.to_thread(_channel_store(stores).list)
    counts: dict[str, int] = {}
    for artifact in await _filed(stores):
        assert artifact.channel is not None
        key = artifact.channel.casefold()
        counts[key] = counts.get(key, 0) + 1
    return ChannelsResponse(
        channels=[
            Channel(name=name, artifact_count=counts.get(name.casefold(), 0))
            for name in names
        ]
    )


@channels_router.post(
    "",
    response_model=Channel,
    status_code=status.HTTP_201_CREATED,
    responses={
        400: {"description": "Invalid name"},
        409: {"description": "A channel of that name exists"},
    },
)
async def create_channel(payload: CreateChannelRequest, stores: _Stores) -> Channel:
    """Create a channel. Names are unique ignoring letter case."""
    name = payload.name.strip()
    if not valid_channel_name(name):
        raise Invalid(
            "Channel names are 1 to 48 letters, digits, spaces, - and _, "
            "starting with a letter or digit"
        )
    try:
        await asyncio.to_thread(_channel_store(stores).create, name)
    except ChannelExists:
        raise Conflict(f"A channel named {name!r} exists")
    return Channel(name=name)


@channels_router.delete(
    "/{name}",
    response_model=DeleteResponse,
    responses={404: {"description": "Channel not found"}},
)
async def delete_channel(name: str, stores: _Stores) -> DeleteResponse:
    """Delete a channel. Its artifacts stay in their projects, unfiled."""
    removed = await asyncio.to_thread(_channel_store(stores).delete, name)
    if removed is None:
        raise NotFound("Channel not found")
    persisted = await _load(stores.projects)
    artifacts = _artifact_store(stores)
    for project in persisted.projects:
        await asyncio.to_thread(artifacts.clear_channel, project.id, removed)
    return DeleteResponse()


@channels_router.get(
    "/{name}/artifacts",
    response_model=ChannelArtifactsResponse,
    responses={404: {"description": "Channel not found"}},
)
@reads
async def list_channel_artifacts(
    name: str, stores: _Stores
) -> ChannelArtifactsResponse:
    """The artifacts filed in a channel, from every project, archived ones
    included."""
    found = await asyncio.to_thread(_channel_store(stores).find, name)
    if found is None:
        raise NotFound("Channel not found")
    folded = found.casefold()
    filed = [a for a in await _filed(stores) if (a.channel or "").casefold() == folded]
    filed.sort(key=lambda a: a.updated_at, reverse=True)
    return ChannelArtifactsResponse(channel=found, artifacts=filed)
