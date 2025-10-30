"""Interactive action handlers (modals, buttons, shortcuts)."""

import json

from ..message_posting import post_anonymous_message
from ..utils import audit_log, send_ephemeral_error


def build_anonymous_reply_modal(channel_id: str, thread_ts: str, user_id: str) -> dict:
    """Build the anonymous reply modal with rich text input."""
    return {
        "type": "modal",
        "callback_id": "anonymous_reply_modal",
        "title": {"type": "plain_text", "text": "spill that brainrot 🧠"},
        "submit": {"type": "plain_text", "text": "send it fr"},
        "close": {"type": "plain_text", "text": "nvm"},
        "blocks": [
            {
                "type": "input",
                "block_id": "reply_text_block",
                "element": {
                    "type": "rich_text_input",
                    "action_id": "reply_text",
                    "placeholder": {"type": "plain_text", "text": "type your brainrot here no cap (formatting bussin)"},
                },
                "label": {"type": "plain_text", "text": "your brainrot take"},
            }
        ],
        "private_metadata": json.dumps({"channel": channel_id, "thread_ts": thread_ts, "user_id": user_id}),
    }


def handle_reply_button(ack, body, client):
    """Handle the reply button click."""
    ack()

    user_id = body["user"]["id"]
    trigger_id = body["trigger_id"]

    # Parse the button value
    button_value = json.loads(body["actions"][0]["value"])
    channel_id = button_value["channel"]
    thread_ts = button_value["thread_ts"]

    # Open a modal for the user to type their reply
    try:
        client.views_open(trigger_id=trigger_id, view=build_anonymous_reply_modal(channel_id, thread_ts, user_id))

        audit_log("REPLY_MODAL_OPENED", user_id, channel_id, thread_ts, "Modal opened from button")

    except Exception as e:
        audit_log("ERROR", user_id, channel_id, thread_ts, f"Failed to open modal: {e}")


def handle_reply_modal_submission(ack, body, client, view, bot_name, emoji_lookup, character_cache, thread_cache, send_notifications):
    """Handle the anonymous reply modal submission."""
    ack()

    # Get the metadata
    metadata_dict = json.loads(view["private_metadata"])
    channel_id = metadata_dict["channel"]
    thread_ts = metadata_dict["thread_ts"]
    user_id = metadata_dict["user_id"]

    # Get the reply text - now using rich_text_input
    reply_input = view["state"]["values"]["reply_text_block"]["reply_text"]

    # Rich text input provides rich_text_value (structured) and also plain text fallback
    rich_text_value = reply_input.get("rich_text_value")

    # For validation, check if there's any content
    # Get plain text version for validation and audit logging
    plain_text = ""
    if rich_text_value and "elements" in rich_text_value:
        # Extract text from rich_text structure for validation
        for section in rich_text_value["elements"]:
            if "elements" in section:
                for element in section["elements"]:
                    if element.get("type") == "text":
                        plain_text += element.get("text", "")

    if not plain_text.strip():
        return

    try:
        # Post the reply using common function
        post_anonymous_message(
            client=client,
            channel_id=channel_id,
            bot_name=bot_name,
            emoji_lookup=emoji_lookup,
            character_cache=character_cache,
            thread_cache=thread_cache,
            thread_ts=thread_ts,
            blocks=[rich_text_value] if rich_text_value else None,
            text=plain_text,  # Fallback text for notifications
            user_id=user_id,
            action="ANONYMOUS_REPLY",
            send_notifications_callback=send_notifications,
        )

    except Exception as e:
        audit_log("ERROR", user_id, channel_id, thread_ts, f"Failed to post reply: {e}")
        client.chat_postMessage(channel=user_id, text=f"❌ lowkey couldn't post that: {str(e)}")


def handle_message_shortcut(ack, shortcut, client, allowed_channels):
    """Handle the 'Reply Anonymously' message shortcut."""
    ack()

    user_id = shortcut["user"]["id"]
    trigger_id = shortcut["trigger_id"]

    # Get message context
    message = shortcut["message"]
    channel_id = shortcut["channel"]["id"]
    message_ts = message["ts"]
    thread_ts = message.get("thread_ts")  # Will be None if this is a parent message

    # Determine the thread timestamp to reply to
    # If the message is already in a thread, use thread_ts
    # If it's a parent message, use its own timestamp to start/continue the thread
    target_thread_ts = thread_ts if thread_ts else message_ts

    # Validate channel is in allowed channels
    if channel_id not in allowed_channels:
        send_ephemeral_error(client, channel_id, user_id, "❌ nah can't drop brainrot here fr", "shortcut rejection")
        audit_log("SHORTCUT_REJECTED", user_id, channel_id, target_thread_ts, "Channel not allowed")
        return

    # Open the modal for the user to compose their reply
    try:
        client.views_open(trigger_id=trigger_id, view=build_anonymous_reply_modal(channel_id, target_thread_ts, user_id))

        audit_log("SHORTCUT_REPLY_MODAL_OPENED", user_id, channel_id, target_thread_ts, "Modal opened from message shortcut")

    except Exception as e:
        audit_log("ERROR", user_id, channel_id, target_thread_ts, f"Failed to open modal from shortcut: {e}")
