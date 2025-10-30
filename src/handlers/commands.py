"""Slash command handlers."""

from ..message_posting import post_anonymous_message
from ..utils import audit_log, send_ephemeral_error


def handle_anonymous_command(ack, command, client, bot_name, allowed_channels, emoji_lookup, character_cache, thread_cache, send_notifications):
    """Handle the /brainrot slash command."""
    ack()  # Acknowledge the command immediately

    user_id = command["user_id"]
    channel_id = command["channel_id"]
    text = command.get("text", "").strip()
    thread_ts = command.get("thread_ts")  # Check if used in a thread

    # Validate channel
    if channel_id not in allowed_channels:
        send_ephemeral_error(
            client, channel_id, user_id, "❌ nah fam, `/brainrot` ain't allowed here fr fr", "channel not allowed"
        )
        audit_log("ANONYMOUS_REJECTED", user_id, channel_id, thread_ts, "Channel not allowed")
        return

    # Validate message text
    if not text:
        send_ephemeral_error(
            client, channel_id, user_id, "❌ yo you forgot the message lol. usage: `/brainrot [spill your brainrot]`", "validation"
        )
        return

    try:
        # Post the anonymous message using common function
        post_anonymous_message(
            client=client,
            channel_id=channel_id,
            bot_name=bot_name,
            emoji_lookup=emoji_lookup,
            character_cache=character_cache,
            thread_cache=thread_cache,
            text=text,
            thread_ts=thread_ts,
            user_id=user_id,
            action="ANONYMOUS_POST",
            send_notifications_callback=send_notifications,
        )

    except Exception as e:
        audit_log("ERROR", user_id, channel_id, thread_ts, f"Failed to post: {e}")
        send_ephemeral_error(client, channel_id, user_id, f"❌ we're cooked fam, couldn't post: {str(e)}", "post failed")
