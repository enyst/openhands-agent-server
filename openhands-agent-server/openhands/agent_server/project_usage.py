"""What a project has cost: the LLM usage of its conversations, summed.

Each conversation keeps its own usage in its saved state
(``ConversationState.stats``). The conversation service already composes that
state into ``ConversationInfo`` for the conversation list, and caches it until
``base_state.json`` changes, so a project's usage is a sum over its members
read from there: no event log is read, and no running step is waited on.

Membership is the ``project`` tag. Resolved and archived members keep it, so
they keep counting; a conversation removed from the project stops counting.
"""

from collections.abc import Iterable
from uuid import UUID

from pydantic import BaseModel, Field

from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.models import ConversationInfo
from openhands.sdk.conversation.types import PROJECT_TAG_KEY
from openhands.sdk.llm.utils.metrics import Metrics, MetricsSnapshot
from openhands.sdk.utils.datetime import OpenHandsUUID


class ProjectConversationUsage(BaseModel):
    conversation_id: OpenHandsUUID
    title: str | None = None
    coordinator: bool = Field(
        default=False, description="Whether this is the project's coordinator."
    )
    usage: MetricsSnapshot | None = Field(
        default=None,
        description=(
            "The conversation's own usage, all its models together. `null` when "
            "its saved state can't be read."
        ),
    )


class ProjectUsage(BaseModel):
    project_id: OpenHandsUUID
    total: MetricsSnapshot = Field(
        description=(
            "Every member conversation's usage, summed. Its `currency` is `null` "
            "when the costs were in different currencies: see `by_currency`."
        )
    )
    by_currency: list[MetricsSnapshot] = Field(
        default_factory=list,
        description=(
            "The cost split by `currency`, one entry each, by currency code; "
            "costs are never added across currencies here."
        ),
    )
    complete: bool = Field(
        description=(
            "Whether every member's usage could be read. When `false`, `total` "
            "leaves out the conversations whose `usage` is `null`."
        )
    )
    models: list[MetricsSnapshot] = Field(
        default_factory=list,
        description=(
            "The total by model and currency, costliest first; unused models left out."
        ),
    )
    conversations: list[ProjectConversationUsage] = Field(
        default_factory=list,
        description="The coordinator first, then the others, costliest first.",
    )


def _used(metrics: Metrics) -> bool:
    tokens = metrics.accumulated_token_usage
    return metrics.accumulated_cost > 0 or (
        tokens is not None and tokens.prompt_tokens + tokens.completion_tokens > 0
    )


def _cost(row: ProjectConversationUsage) -> float:
    return row.usage.accumulated_cost if row.usage is not None else 0.0


def sum_project_usage(
    project_id: UUID,
    coordinator_id: UUID | None,
    members: Iterable[tuple[UUID, str | None, ConversationInfo | None]],
) -> ProjectUsage:
    """Sum the members' usage: ``(id, title, info)`` each, ``info`` ``None``
    when the conversation's state can't be read."""
    total = Metrics()
    by_model: dict[tuple[str, str | None], Metrics] = {}
    by_currency: dict[str | None, Metrics] = {}
    rows: list[ProjectConversationUsage] = []
    for conversation_id, title, info in members:
        usage: MetricsSnapshot | None = None
        if info is not None:
            for metrics in info.stats.usage_to_metrics.values():
                total.merge(metrics)
                model = by_model.setdefault(
                    (metrics.model_name, metrics.currency),
                    Metrics(model_name=metrics.model_name),
                )
                model.merge(metrics)
                if metrics.accumulated_cost > 0:
                    by_currency.setdefault(metrics.currency, Metrics()).merge(metrics)
            usage = info.stats.get_combined_metrics().get_snapshot()
        rows.append(
            ProjectConversationUsage(
                conversation_id=conversation_id,
                title=title,
                coordinator=conversation_id == coordinator_id,
                usage=usage,
            )
        )
    models = sorted(
        (m for m in by_model.values() if _used(m)),
        key=lambda m: m.accumulated_cost,
        reverse=True,
    )
    if len(models) == 1:
        total.model_name = models[0].model_name
    # ``sorted`` is stable: the coordinator leads, the rest go costliest first.
    rows.sort(key=lambda row: (not row.coordinator, -_cost(row)))
    return ProjectUsage(
        project_id=project_id,
        total=total.get_snapshot(),
        by_currency=[
            by_currency[currency].get_snapshot()
            for currency in sorted(by_currency, key=lambda code: code or "")
        ],
        complete=all(row.usage is not None for row in rows),
        models=[m.get_snapshot() for m in models],
        conversations=rows,
    )


async def project_usage(
    service: ConversationService, project_id: UUID, coordinator_id: UUID | None
) -> ProjectUsage:
    members = [
        stored
        for stored, _ in await service.list_tagged_conversations(
            PROJECT_TAG_KEY, project_id.hex
        )
    ]
    infos = await service.batch_get_conversations([stored.id for stored in members])
    return sum_project_usage(
        project_id,
        coordinator_id,
        [
            (stored.id, stored.title, info)
            for stored, info in zip(members, infos, strict=True)
        ],
    )
