"""Event handlers for DMs and channel messages."""

from ..message_posting import post_anonymous_message
from ..notifications import send_thread_notifications
from ..utils import audit_log


def handle_message_events(event, client, dm_forward_channel, bot_name, emoji_lookup, character_cache, thread_cache, send_notifications):
    """Handle all message events - both DMs and channel messages."""

    # Debug logging
    audit_log(
        "DEBUG",
        "system",
        event.get("channel", "unknown"),
        event.get("thread_ts"),
        f"Received message event: type={event.get('channel_type')}, subtype={event.get('subtype')}",
    )

    # Ignore bot messages and message changes/deletions
    if event.get("subtype") or event.get("bot_id"):
        return

    channel_type = event.get("channel_type")

    # Handle DMs
    if channel_type == "im":
        handle_dm(event, client, dm_forward_channel, bot_name, emoji_lookup, character_cache, thread_cache, send_notifications)
    # Handle channel messages (for thread monitoring)
    elif channel_type == "channel":
        handle_channel_message(event, client, emoji_lookup, character_cache, thread_cache, send_notifications)


def handle_dm(event, client, dm_forward_channel, bot_name, emoji_lookup, character_cache, thread_cache, send_notifications):
    """Forward DMs to the designated channel."""
    user_id = event["user"]
    text = event.get("text", "")

    if not text.strip():
        return

    try:
        # Forward the DM to the designated channel using common function
        post_anonymous_message(
            client=client,
            channel_id=dm_forward_channel,
            bot_name=bot_name,
            emoji_lookup=emoji_lookup,
            character_cache=character_cache,
            thread_cache=thread_cache,
            text=text,
            user_id=user_id,
            action="DM_FORWARD",
            send_notifications_callback=send_notifications,
        )

        # Send confirmation to user with channel link
        client.chat_postMessage(
            channel=event["channel"], text=f"✅ bet, forwarded that anonymously to <#{dm_forward_channel}> 🤫"
        )

    except Exception as e:
        audit_log("ERROR", user_id, event["channel"], None, f"Failed to forward DM: {e}")
        client.chat_postMessage(channel=event["channel"], text=f"❌ oof couldn't forward that: {str(e)}")


def handle_channel_message(event, client, emoji_lookup, character_cache, thread_cache, send_notifications):
    """Monitor channel messages for replies to threads with anonymous participants."""

    # Check if this is a thread reply
    thread_ts = event.get("thread_ts")
    if not thread_ts:
        return

    user_id = event["user"]
    channel_id = event["channel"]
    text = event.get("text", "")

    # Check if this message has anonymous metadata (was posted via bot)
    metadata = event.get("metadata")
    is_anonymous = False
    character = None

    if metadata and metadata.get("event_type") == "anonymous_post":
        payload = metadata.get("event_payload", {})
        # Verify the user_id in metadata matches (for security)
        metadata_user_id = payload.get("user_id")
        character = payload.get("character")
        if metadata_user_id == user_id:
            is_anonymous = True

    audit_log("DEBUG", "system", channel_id, thread_ts, f"Processing thread reply from {user_id} (anonymous={is_anonymous})")

    # Send notifications to all participants (except the replier)
    send_notifications(
        client, channel_id, thread_ts, user_id, text, emoji_lookup, character_cache, thread_cache, is_anonymous, character
    )
