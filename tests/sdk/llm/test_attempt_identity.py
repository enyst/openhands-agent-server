import asyncio
import json
from contextlib import closing
from uuid import uuid4

import pytest

from openhands.sdk.context.view.properties.batch_atomicity import BatchAtomicityProperty
from openhands.sdk.conversation.visualizer.default import DefaultConversationVisualizer
from openhands.sdk.event import (
    ActionEvent,
    Condensation,
    Event,
    MessageEvent,
    ObservationEvent,
)
from openhands.sdk.llm import Message, TextContent
from tests.sdk.llm.attempt_support import (
    Provider,
    error_reply,
    llm,
    opened,
    text_reply,
    tool_reply,
)


@pytest.mark.parametrize("use_async", [False, True])
@pytest.mark.parametrize("reuse", ["response", "tool", "both"])
async def test_reused_ids_preserve_independent_tool_turns_after_reload(
    tmp_path, monkeypatch, use_async, reuse
):

    cid = uuid4()
    with closing(Provider()) as provider:
        first = tool_reply("one")
        extra = tool_reply("parallel", call_id="sibling")
        first.body["choices"][0]["message"]["tool_calls"].extend(
            extra.body["choices"][0]["message"]["tool_calls"]
        )
        second = tool_reply(
            "two", call_id="call_2" if reuse == "response" else "call_1"
        )
        second.body["usage"] = {
            "prompt_tokens": 42,
            "completion_tokens": 6,
            "total_tokens": 48,
        }
        done = text_reply("done")
        if reuse == "tool":
            second.body["id"] = "chatcmpl-1"
            done.body["id"] = "chatcmpl-2"
        provider.script(error_reply(), first, second, done)
        with opened(provider, tmp_path, cid) as conv:
            conv.send_message("Use the tools.")
            if use_async:
                await conv.arun()
            else:
                conv.run()

        with opened(provider, tmp_path, cid) as conv:
            events = list(conv.state.events)
            a, sibling, b = [e for e in events if isinstance(e, ActionEvent)]
            (message,) = [
                e for e in events if isinstance(e, MessageEvent) and e.source == "agent"
            ]
            assert [a.llm_response_id, b.llm_response_id, message.llm_response_id] == [
                reply.body["id"] for reply in (first, second, done)
            ]
            assert (a.tool_call_id == b.tool_call_id) == (reuse != "response")
            outcomes = [e for e in events if isinstance(e, ObservationEvent)]
            assert {(e.action_id, e.tool_call_id) for e in outcomes} == {
                (e.id, e.tool_call_id) for e in (a, sibling, b)
            }
            assert conv.state.get_unmatched_actions(events) == []
            batches = BatchAtomicityProperty()
            assert batches.enforce([b], events) == set()
            assert batches.enforce([a, b], events) == {a.id}
            assert batches.enforce([a, sibling], events) == set()
            assert a.llm_attempt_id == sibling.llm_attempt_id
            ids = [a.llm_attempt_id, b.llm_attempt_id, message.llm_attempt_id]
            assert None not in ids and len(set(ids)) == 3
            assert "attempt_id" not in json.dumps(provider.requests)
            assert message.model_copy(update={"source": "user"}).llm_attempt_id is None
            metrics = conv.state.stats.get_combined_metrics()
            assert [v.attempt_id for v in metrics.token_usages] == ids
            visualizer = DefaultConversationVisualizer()
            visualizer.initialize(conv.state)
            assert visualizer._find_request_usage(a) == metrics.token_usages[0]
            assert visualizer._find_request_usage(b) == metrics.token_usages[1]
            assert [visualizer._claim_batch_primary(v) for v in [a, sibling, b]] == [
                True,
                False,
                True,
            ]
            assert all("llm_attempt_id" not in e.model_dump() for e in (a, message))
            assert "attempt_id" not in a.tool_call.to_chat_dict()
            assert "attempt_id" not in a.tool_call.to_responses_dict()
            old = [
                ActionEvent.model_validate(
                    e.model_dump(exclude={"tool_call": {"attempt_id"}})
                )
                for e in (a, sibling)
            ]
            assert all(e.llm_attempt_id is None for e in old)
            assert batches.enforce([old[0], b], [*old, b]) == {a.id}


def test_condensation_keeps_its_live_link_out_of_the_strict_event_schema():
    event = Condensation(llm_attempt_id="attempt", llm_response_id="response")
    assert event.llm_attempt_id == "attempt"
    assert "llm_attempt_id" not in event.model_dump()
    assert Event.model_validate_json(event.model_dump_json()).id == event.id


async def test_concurrent_replies_keep_their_own_usage():

    with closing(Provider()) as provider:
        model = llm(provider)
        one = text_reply("one")
        two = text_reply("two")
        two.body["usage"] = {
            "prompt_tokens": 42,
            "completion_tokens": 6,
            "total_tokens": 48,
        }
        provider.script(one, two)
        messages = [Message(role="user", content=[TextContent(text="Reply.")])]
        results = await asyncio.gather(
            model.acompletion(messages), model.acompletion(messages)
        )
    assert results[0].id == results[1].id
    assert results[0].attempt_id != results[1].attempt_id
    by_attempt = {
        usage.attempt_id: usage.prompt_tokens for usage in model.metrics.token_usages
    }
    assert len(by_attempt) == 2
    for result in results:
        content = result.message.content[0]
        assert isinstance(content, TextContent)
        assert by_attempt[result.attempt_id] == {"one": 11, "two": 42}[content.text]
