"""Observe terminal text through callbacks and reload a persisted conversation."""

from sdk_verify import emit, make_llm, run_paths

from openhands.sdk import Agent, Conversation
from openhands.sdk.event import ActionEvent, MessageEvent
from openhands.sdk.llm import TextContent
from openhands.sdk.tool.builtins.finish import FinishAction


def message_text(event):
    if isinstance(event, MessageEvent):
        text = "".join(
            part.text
            for part in event.llm_message.content
            if isinstance(part, TextContent)
        )
        return [event.source, text]
    if isinstance(event, ActionEvent) and isinstance(event.action, FinishAction):
        return ["finish", event.action.message]
    return None


def verify(script):
    paths = run_paths()
    agent = Agent(llm=make_llm(script=script), tools=[])
    config = {
        "agent": agent,
        "workspace": str(paths["workspace"]),
        "persistence_dir": str(paths["run"] / "outward-filter"),
        "visualizer": None,
    }
    delivered = []

    def receive(event):
        text = message_text(event)
        if text is not None:
            delivered.append(text)

    conversation = Conversation(**config, callbacks=[receive])
    try:
        conversation.set_outward_text_filter(str.upper)
        conversation.send_message("keep this prompt")
        conversation.run()
        conversation_id = conversation.id
    finally:
        conversation.close()

    reloaded = Conversation(**config, conversation_id=conversation_id)
    try:
        with reloaded.state:
            stored = [
                text
                for event in reloaded.state.events
                if (text := message_text(event)) is not None
            ]
    finally:
        reloaded.close()

    return {
        "user": next(text for source, text in stored if source == "user"),
        "agent": next(text for source, text in stored if source != "user"),
        "callback_matches_storage": delivered == stored,
    }


emit(
    {
        "answer": verify([{"text": "plain reply"}]),
        "finish": verify([{"finish": "finished reply"}]),
    }
)
