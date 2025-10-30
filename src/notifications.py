"""Thread notification functionality."""

import json

from .characters import get_emoji_for_character
from .message_posting import fetch_thread_participants
from .utils import audit_log


def send_thread_notifications(
    client,
    channel_id: str,
    thread_ts: str,
    replier_user_id: str,
    reply_text: str,
    emoji_lookup: dict,
    character_cache,
    thread_cache,
    is_anonymous_reply: bool = False,
    replier_character: str = None,
):
    """
    Send notifications to all anonymous participants in a thread (except the replier).

    This is called both when regular users reply to a thread AND when anonymous messages are posted.

    Args:
        client: Slack client
        channel_id: Channel ID
        thread_ts: Thread timestamp
        replier_user_id: User ID of the replier
        reply_text: Text of the reply
        emoji_lookup: Character to emoji mapping
        character_cache: Character assignment cache
        thread_cache: Thread participants cache
        is_anonymous_reply: Whether this reply was posted anonymously (via bot)
        replier_character: Character name if anonymous, None otherwise
    """
    # Fetch all anonymous participants in this thread
    # This will check cache first, then fetch from API if needed
    participants = fetch_thread_participants(client, channel_id, thread_ts, thread_cache, character_cache)

    # If no participants, nothing to notify
    if not participants:
        return

    # Filter out the user who just replied
    participants_to_notify = [p for p in participants if p != replier_user_id]

    if not participants_to_notify:
        return

    # Get permalink to the thread for easy navigation
    try:
        permalink_response = client.chat_getPermalink(channel=channel_id, message_ts=thread_ts)
        thread_link = permalink_response.get("permalink", "")
    except Exception as e:
        audit_log("ERROR", "system", channel_id, thread_ts, f"Failed to get permalink: {e}")
        thread_link = ""

    # Get replier's real name if they're not posting anonymously
    replier_name = None
    if not is_anonymous_reply:
        try:
            user_info = client.users_info(user=replier_user_id)
            if user_info.get("ok"):
                user = user_info.get("user", {})
                # Prefer display_name, fall back to real_name
                replier_name = user.get("profile", {}).get("display_name") or user.get("real_name") or "someone"
        except Exception as e:
            audit_log("ERROR", "system", channel_id, thread_ts, f"Failed to fetch user info for {replier_user_id}: {e}")
            replier_name = "someone"

    # Notify each participant
    for participant_id in participants_to_notify:
        try:
            # Build the message text with link embedded in "thread"
            if thread_link:
                thread_text = f"<{thread_link}|thread>"
            else:
                thread_text = "thread"

            # Build header based on whether replier is anonymous or not
            if is_anonymous_reply and replier_character:
                # Anonymous reply - show character with emoji
                replier_emoji_name = get_emoji_for_character(replier_character, emoji_lookup)
                # For markdown text, use :emoji_name: format
                header = (
                    f"💬 *yo :{replier_emoji_name}: {replier_character} replied to the {thread_text}:*"
                    if replier_emoji_name
                    else f"💬 *yo {replier_character} replied to the {thread_text}:*"
                )
            else:
                # Regular reply - show real user name
                header = f"💬 *yo {replier_name} replied to the {thread_text}:*"

            # Format text as blockquote - add > to each line for multiline support
            quoted_text = "\n".join(f"> {line}" for line in reply_text.split("\n"))
            message_text = f"{header}\n\n{quoted_text}"

            # Send DM with reply button
            client.chat_postMessage(
                channel=participant_id,
                text="💬 yo someone replied to the thread:",
                blocks=[
                    {"type": "section", "text": {"type": "mrkdwn", "text": message_text}},
                    {
                        "type": "actions",
                        "elements": [
                            {
                                "type": "button",
                                "text": {"type": "plain_text", "text": "drop more brainrot 🗣️"},
                                "action_id": "reply_to_thread",
                                "value": json.dumps({"channel": channel_id, "thread_ts": thread_ts}),
                            }
                        ],
                    },
                ],
            )

            # Build audit log details
            if is_anonymous_reply:
                audit_details = f"Notified about reply from {replier_user_id} (character={replier_character})"
            else:
                audit_details = f"Notified about reply from {replier_user_id} (name={replier_name})"

            audit_log("THREAD_REPLY_NOTIFICATION", participant_id, channel_id, thread_ts, audit_details)

        except Exception as e:
            audit_log("ERROR", participant_id, channel_id, thread_ts, f"Failed to send notification: {e}")
