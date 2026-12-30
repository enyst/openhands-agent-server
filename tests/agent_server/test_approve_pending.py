"""A message sent with ``approve_pending=False`` never approves a waiting step."""

from functools import partial
from uuid import uuid4

import pytest

from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.exceptions import ConversationAwaitsConfirmation
from openhands.agent_server.models import ConfirmationResponseRequest
from openhands.sdk.conversation.state import ConversationExecutionStatus
from openhands.sdk.event import MessageEvent
from openhands.sdk.llm import Message, TextContent
from openhands.sdk.security.confirmation_policy import AlwaysConfirm
from openhands.sdk.testing import TestLLM
from openhands.sdk.tool import Tool
from tests.agent_server.stress.scripts import (
    start_conversation_with_test_llm,
    text_message,
)
from tests.sdk.conversation.step_hold_tool import GATE, StepHoldTool, step_hold_call


WAITING = ConversationExecutionStatus.WAITING_FOR_CONFIRMATION


@pytest.mark.parametrize("sender", ["member", "outside, accepted", "outside, rejected"])
async def test_message_while_a_step_waits(tmp_path, sender):
    GATE.started.clear()
    GATE.release.set()
    (tmp_path / "ws").mkdir()
    async with ConversationService(conversations_dir=tmp_path / "c") as service:
        info = await start_conversation_with_test_llm(
            service,
            parent_llm=TestLLM.from_messages([step_hold_call(), text_message("ok")]),
            workspace_dir=str(tmp_path / "ws"),
            usage_id="approve-pending",
            tools=[Tool(name=StepHoldTool.name)],
        )
        event_service = await service.get_event_service(info.id)
        assert event_service is not None
        event_service.get_conversation().set_confirmation_policy(AlwaysConfirm())
        await event_service.run()
        assert await event_service.wait_for_run_completion(timeout=10) == WAITING

        send = partial(
            event_service.send_message,
            Message(role="user", content=[TextContent(text="no, stop!")]),
            run=True,
            message_id=uuid4(),
            approve_pending=sender == "member",
        )
        if sender == "member":
            await send()
        else:
            for _ in range(2):  # the resend is told the same
                with pytest.raises(ConversationAwaitsConfirmation):
                    await send()
            assert await event_service.wait_for_run_completion(timeout=10) == WAITING
            assert not GATE.started.is_set()
            await event_service.respond_to_confirmation(
                ConfirmationResponseRequest(accept=sender == "outside, accepted")
            )
            await event_service.wait_for_run_completion(timeout=10)
            await send()
        status = await event_service.wait_for_run_completion(timeout=10)

        assert status == ConversationExecutionStatus.FINISHED
        assert GATE.started.is_set() == (sender != "outside, rejected")
        # Read once, whatever was decided; nothing is left to run for.
        await send()
        events = list(event_service.get_conversation().state.events)
        assert [e.source for e in events if isinstance(e, MessageEvent)] == [
            "user",  # the first prompt
            "user",
            "agent",
        ]
