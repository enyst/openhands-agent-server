"""A message one conversation sends another, marked with its sender.

Usage: sender.py

The receiving conversation gets a plain user message, a relayed message and
a user message with display attribution. Inspect the saved events before
and after a reload and the message the model would receive.
"""

import uuid

from sdk_verify import emit, make_llm, run_paths

from openhands.sdk import Agent, Conversation
from openhands.sdk.conversation.types import (
    CONVERSATION_SENDER_PREFIX,
    conversation_sender,
)
from openhands.sdk.event import MessageAuthor, MessageEvent


paths = run_paths()
store = paths["run"] / "sender-store"


def open_conversation(conversation_id=None):
    return Conversation(
        agent=Agent(llm=make_llm(script=[{"finish": "done"}]), tools=[]),
        workspace=str(paths["workspace"]),
        persistence_dir=str(store),
        conversation_id=conversation_id,
        visualizer=None,
    )


def user_messages(conversation) -> list[dict]:
    with conversation.state:
        return [
            {
                "text": event.llm_message.content[0].text,
                "sender": event.sender,
                **({"author": event.author.model_dump()} if event.author else {}),
                "serialized_author": "author" in event.model_dump(),
                "model_message": event.to_llm_message().model_dump(mode="json"),
            }
            for event in conversation.state.events
            if isinstance(event, MessageEvent) and event.source == "user"
        ]


sender_conv = open_conversation()
receiver = open_conversation()
receiver_id = receiver.id
value = conversation_sender(sender_conv.id)
receiver.send_message("QA_S04_FROM_USER")
receiver.send_message("QA_S04_FROM_CONVERSATION", sender=value)
receiver.send_message(
    "QA_S04_FROM_MEMBER", author=MessageAuthor(id="member:qa", name="QA Member")
)
in_memory = user_messages(receiver)
receiver.close()
reloaded = open_conversation(receiver_id)
after_reload = user_messages(reloaded)
reloaded.close()
sender_conv.close()

emit(
    {
        "prefix": CONVERSATION_SENDER_PREFIX,
        "value": value,
        "value_is_prefix_plus_hex": value
        == CONVERSATION_SENDER_PREFIX + sender_conv.id.hex,
        "hex_parses": uuid.UUID(value.removeprefix(CONVERSATION_SENDER_PREFIX))
        == sender_conv.id,
        "in_memory": in_memory,
        "after_reload": after_reload,
    }
)
