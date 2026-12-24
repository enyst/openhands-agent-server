"""A message sent with ``approve_pending=False`` never approves a waiting step."""

import pytest

from openhands.agent_server.conversation_service import ConversationService
from openhands.agent_server.models import ConfirmationResponseRequest
from openhands.sdk.conversation.state import ConversationExecutionStatus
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


@pytest.mark.parametrize("approve_pending", [True, False])
async def test_message_while_a_step_waits(tmp_path, approve_pending):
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

        await event_service.send_message(
            Message(role="user", content=[TextContent(text="no, stop!")]),
            run=True,
            approve_pending=approve_pending,
        )
        status = await event_service.wait_for_run_completion(timeout=10)

        assert GATE.started.is_set() == approve_pending
        if not approve_pending:
            assert status == WAITING
            await event_service.respond_to_confirmation(
                ConfirmationResponseRequest(accept=True)
            )
            status = await event_service.wait_for_run_completion(timeout=10)
        assert status == ConversationExecutionStatus.FINISHED
        assert GATE.started.is_set()
