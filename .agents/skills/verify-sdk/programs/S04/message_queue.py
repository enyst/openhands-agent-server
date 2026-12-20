"""Verify an in-process conversation's queue with a scripted, gated model."""

import asyncio
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager

from pydantic import PrivateAttr
from S01.sleeper import SleeperTool
from sdk_verify import emit, run_paths, script_messages

from openhands.sdk import Agent, Conversation, TextContent, Tool
from openhands.sdk.conversation.exceptions import ConversationRunError
from openhands.sdk.event import ActionEvent, MessageEvent, ObservationEvent
from openhands.sdk.testing import TestLLM


class GatedLLM(TestLLM):
    _started: threading.Event = PrivateAttr(default_factory=threading.Event)
    _released: threading.Event = PrivateAttr(default_factory=threading.Event)

    def completion(self, *args, **kwargs):
        if self.call_count == 0:
            self._started.set()
            if not self._released.wait(timeout=15):
                raise TimeoutError("The queue driver did not release the model call")
        return super().completion(*args, **kwargs)


@contextmanager
def active_turn(conversation, llm, *, asynchronous=False):
    def run():
        if asynchronous:
            return asyncio.run(conversation.arun())
        return conversation.run()

    with ThreadPoolExecutor(max_workers=1) as executor:
        turn = executor.submit(run)
        try:
            if not llm._started.wait(timeout=15):
                raise TimeoutError("The scripted model call did not start")
            yield
        finally:
            llm._released.set()
        turn.result(timeout=30)


def new_conversation(llm, **kwargs):
    return Conversation(
        agent=Agent(llm=llm, tools=[Tool(name=SleeperTool.__name__)]),
        workspace=str(run_paths()["workspace"]),
        visualizer=None,
        **kwargs,
    )


def message_text(message):
    return "".join(
        part.text for part in message.content if isinstance(part, TextContent)
    )


def messages(conversation):
    return [
        message_text(event.llm_message)
        for event in conversation.state.events
        if isinstance(event, MessageEvent)
    ]


def queue_texts(conversation):
    return [message_text(entry.message) for entry in conversation.queued_messages]


def deliver(asynchronous):
    llm = GatedLLM.from_messages(
        script_messages(
            [{"text": "first reply"}, {"text": "second reply"}, {"text": "third reply"}]
        )
    )
    with closing(new_conversation(llm, max_iteration_per_run=2)) as conversation:
        sent_at_idle = conversation.queue_message("start") is None
        with active_turn(conversation, llm, asynchronous=asynchronous):
            conversation.send_message("next", delivery="queue")
            conversation.send_message("last", delivery="queue")
            pending = queue_texts(conversation)
            before = messages(conversation)
        return {
            "sent_at_idle": sent_at_idle,
            "before": before,
            "pending": pending,
            "messages": messages(conversation),
            "after": queue_texts(conversation),
            "status": conversation.state.execution_status.value,
        }


def failed_turn():
    llm = GatedLLM.from_messages([RuntimeError("scripted model failure")])
    with closing(new_conversation(llm)) as conversation:
        conversation.send_message("start")
        raised = False
        try:
            with active_turn(conversation, llm):
                conversation.send_message("later", delivery="queue")
        except ConversationRunError:
            raised = True
        return {
            "raised": raised,
            "messages": messages(conversation),
            "pending": queue_texts(conversation),
            "status": conversation.state.execution_status.value,
        }


def controls():
    llm = GatedLLM.from_messages(
        script_messages(
            [
                {"tool": "sleeper", "args": {"label": "step", "seconds": 0}},
                {"text": "reply"},
            ]
        )
    )
    with closing(new_conversation(llm)) as conversation:
        conversation.send_message("start")
        with active_turn(conversation, llm):
            drop = conversation.queue_message("drop")
            send = conversation.queue_message("send")
            pending = queue_texts(conversation)
            removed = conversation.remove_queued_message(drop.id)
            after_remove = queue_texts(conversation)
            sent_now = conversation.send_queued_message_now(send.id)
            missing = conversation.remove_queued_message(drop.id)
            repeated_send = conversation.send_queued_message_now(send.id)
            empty_during_call = not conversation.queued_messages
        trace = [
            f"{event.source}:{message_text(event.llm_message)}"
            if isinstance(event, MessageEvent)
            else type(event).__name__
            for event in conversation.state.events
            if isinstance(event, (ActionEvent, ObservationEvent, MessageEvent))
        ]
        return {
            "pending": pending,
            "removed": removed,
            "after_remove": after_remove,
            "sent_now": sent_now,
            "missing": missing,
            "repeated_send": repeated_send,
            "empty_during_call": empty_during_call,
            "trace": trace,
            "after": queue_texts(conversation),
        }


def persistence():
    llm = GatedLLM.from_messages(
        script_messages([{"tool": "sleeper", "args": {"label": "step", "seconds": 0}}])
    )
    path = str(run_paths()["conversations"])
    with closing(new_conversation(llm, persistence_dir=path)) as conversation:
        conversation.send_message("start")
        with active_turn(conversation, llm):
            queued = conversation.queue_message("after reopening", sender="qa-sender")
            conversation.pause()
        conversation_id = conversation.id
        status = conversation.state.execution_status.value
    with closing(
        new_conversation(
            TestLLM.from_messages([]),
            persistence_dir=path,
            conversation_id=conversation_id,
        )
    ) as reopened:
        return {
            "status": status,
            "expected": queued.model_dump(mode="json"),
            "restored": [
                entry.model_dump(mode="json") for entry in reopened.queued_messages
            ],
            "messages": messages(reopened),
        }


mode = sys.argv[1]
if mode == "delivery":
    emit({"sync": deliver(False), "async": deliver(True), "failure": failed_turn()})
elif mode == "controls":
    emit(controls())
elif mode == "persistence":
    result = persistence()
    result["same_entry"] = result["restored"] == [result["expected"]]
    emit(result)
else:
    raise SystemExit(f"Unknown message queue mode: {mode}")
