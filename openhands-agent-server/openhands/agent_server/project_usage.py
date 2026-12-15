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
from openhands.sdk.llm.utils.metrics import (
    UNKNOWN_CURRENCY,
    USD,
    Metrics,
    TokenUsage,
)
from openhands.sdk.utils.datetime import OpenHandsUUID


class ProjectSpend(BaseModel):
    """Usage summed over some ledgers, never adding up different currencies."""

    model_name: str | None = Field(
        default=None, description="The model, on a per-model entry."
    )
    cost: float | None = Field(
        default=None,
        description=(
            "The cost, when it is in a single known currency (`currency`); "
            "`null` when it mixes currencies or has amounts of unknown unit: "
            "read `cost_by_currency` and `unknown_unit_costs` then."
        ),
    )
    currency: str | None = Field(
        default=None, description="ISO 4217 code of `cost`; `null` with `cost`."
    )
    cost_by_currency: dict[str, float] = Field(
        default_factory=dict,
        description="The cost per ISO 4217 currency code, for known units.",
    )
    unknown_unit_costs: list[float] = Field(
        default_factory=list,
        description=(
            "Amounts saved without their unit (e.g. an ACP agent's cost from "
            "before currencies were kept), one per ledger. Two of them need not "
            "share a unit, so they are never added up; with any, `cost` is null."
        ),
    )
    priced: bool = Field(
        default=True,
        description=(
            "`false` when some of the tokens came with no cost (a model without "
            "a known price): the cost leaves them out."
        ),
    )
    accumulated_token_usage: TokenUsage | None = None


class ProjectConversationUsage(BaseModel):
    conversation_id: OpenHandsUUID
    title: str | None = None
    coordinator: bool = Field(
        default=False, description="Whether this is the project's coordinator."
    )
    usage: ProjectSpend | None = Field(
        default=None,
        description=(
            "The conversation's own usage, all its models together. `null` when "
            "its saved state can't be read."
        ),
    )


class ProjectUsage(BaseModel):
    project_id: OpenHandsUUID
    total: ProjectSpend = Field(description="Every member conversation's usage.")
    complete: bool = Field(
        description=(
            "Whether every member's usage could be read. When `false`, `total` "
            "leaves out the conversations whose `usage` is `null`."
        )
    )
    models: list[ProjectSpend] = Field(
        default_factory=list,
        description="The total by model, costliest first; unused models left out.",
    )
    conversations: list[ProjectConversationUsage] = Field(
        default_factory=list,
        description="The coordinator first, then the others, costliest first.",
    )


def _unpriced(metrics: Metrics) -> bool:
    tokens = metrics.accumulated_token_usage
    return metrics.accumulated_cost == 0 and (
        tokens is not None and tokens.prompt_tokens + tokens.completion_tokens > 0
    )


class _Tally:
    """Ledgers added up with what a sum alone would lose: whether all of them
    were priced, and which amounts have no known unit (each its own: two of
    them need not share one, so they are never added)."""

    def __init__(self, model_name: str | None = None) -> None:
        self.model_name = model_name
        self.metrics = Metrics()
        self.known: dict[str, float] = {}
        self.unknown: list[float] = []
        self.priced = True

    def add(self, metrics: Metrics) -> None:
        self.metrics.merge(metrics)
        for currency, amount in metrics.cost_by_currency.items():
            if currency == UNKNOWN_CURRENCY:
                self.unknown.append(amount)
            elif amount > 0:
                self.known[currency] = self.known.get(currency, 0.0) + amount
        self.priced = self.priced and not _unpriced(metrics)

    @property
    def amount(self) -> float:
        """For ordering only: the amounts with no regard to their units."""
        return sum(self.known.values()) + sum(self.unknown)

    @property
    def used(self) -> bool:
        tokens = self.metrics.accumulated_token_usage
        return self.amount > 0 or (
            tokens is not None and tokens.prompt_tokens + tokens.completion_tokens > 0
        )

    def spend(self) -> ProjectSpend:
        one_unit = not self.unknown and len(self.known) <= 1
        currency = next(iter(self.known), USD) if one_unit else None
        return ProjectSpend(
            model_name=self.model_name,
            cost=sum(self.known.values()) if one_unit else None,
            currency=currency,
            cost_by_currency=dict(sorted(self.known.items())),
            unknown_unit_costs=list(self.unknown),
            priced=self.priced,
            accumulated_token_usage=self.metrics.accumulated_token_usage,
        )


def sum_project_usage(
    project_id: UUID,
    coordinator_id: UUID | None,
    members: Iterable[tuple[UUID, str | None, ConversationInfo | None]],
) -> ProjectUsage:
    """Sum the members' usage: ``(id, title, info)`` each, ``info`` ``None``
    when the conversation's state can't be read."""
    total = _Tally()
    by_model: dict[str, _Tally] = {}
    rows: list[tuple[ProjectConversationUsage, float]] = []
    for conversation_id, title, info in members:
        own: _Tally | None = None
        if info is not None:
            own = _Tally()
            for metrics in info.stats.usage_to_metrics.values():
                own.add(metrics)
                total.add(metrics)
                name = metrics.model_name
                by_model.setdefault(name, _Tally(name)).add(metrics)
        row = ProjectConversationUsage(
            conversation_id=conversation_id,
            title=title,
            coordinator=conversation_id == coordinator_id,
            usage=own.spend() if own is not None else None,
        )
        rows.append((row, own.amount if own is not None else 0.0))
    models = sorted(
        (m for m in by_model.values() if m.used), key=lambda m: m.amount, reverse=True
    )
    if len(models) == 1:
        total.model_name = models[0].model_name
    # ``sorted`` is stable: the coordinator leads, the rest go costliest first.
    rows.sort(key=lambda entry: (not entry[0].coordinator, -entry[1]))
    return ProjectUsage(
        project_id=project_id,
        total=total.spend(),
        complete=all(row.usage is not None for row, _ in rows),
        models=[m.spend() for m in models],
        conversations=[row for row, _ in rows],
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
