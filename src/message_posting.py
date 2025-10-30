"""Core message posting functionality for anonymous messages."""

from typing import List, TYPE_CHECKING

from .cache import CharacterAssignmentCache, ThreadParticipantsCache
from .characters import get_emoji_for_character
from .utils import audit_log, parse_text_to_rich_text_elements

if TYPE_CHECKING:
    from .notifications import send_thread_notifications


def fetch_thread_participants(
    client, channel_id: str, thread_ts: str, thread_cache: ThreadParticipantsCache, character_cache: CharacterAssignmentCache
) -> List[str]:
    """
    Fetch all anonymous participants from a thread by reading message metadata.
    Also restores character assignments from metadata to the character cache.

    Args:
        client: Slack client
        channel_id: Channel ID
        thread_ts: Thread timestamp
        thread_cache: Thread participants cache
        character_cache: Character assignment cache

    Returns:
        List of user IDs who posted anonymously in this thread.
    """
    # Check cache first
    cached = thread_cache.get_from_cache(thread_ts)
    if cached is not None:
        audit_log("DEBUG", "system", channel_id, thread_ts, f"Found {len(cached)} participants in cache")
        return cached

    audit_log("DEBUG", "system", channel_id, thread_ts, "Fetching participants from API")

    try:
        # Fetch all messages in the thread
        result = client.conversations_replies(
            channel=channel_id, ts=thread_ts, include_all_metadata=True, limit=1000  # May need pagination for very large threads
        )

        participants = []
        for message in result.get("messages", []):
            # Check if message has our anonymous metadata
            metadata = message.get("metadata")
            if metadata and metadata.get("event_type") == "anonymous_post":
                payload = metadata.get("event_payload", {})
                user_id = payload.get("user_id")
                character = payload.get("character")

                if user_id and user_id not in participants:
                    participants.append(user_id)

                # Restore character assignment to cache
                if user_id and character:
                    character_cache.set_character(thread_ts, user_id, character)

        # Cache the results
        thread_cache.set_cache(thread_ts, participants)
        audit_log(
            "SYSTEM", "system", channel_id, thread_ts, f"Fetched {len(participants)} participants and restored character assignments"
        )

        return participants

    except Exception as e:
        audit_log("ERROR", "system", channel_id, thread_ts, f"Failed to fetch thread participants: {e}")
        return []


def post_anonymous_message(
    client,
    channel_id: str,
    bot_name: str,
    emoji_lookup: dict,
    character_cache: CharacterAssignmentCache,
    thread_cache: ThreadParticipantsCache,
    text: str = None,
    thread_ts: str = None,
    blocks: list = None,
    user_id: str = None,
    action: str = "ANONYMOUS_MESSAGE",
    send_notifications_callback=None,
) -> dict:
    """
    Post an anonymous message with proper metadata and participant tracking.

    IMPORTANT: This function ALWAYS logs to audit for every anonymous message posted.

    Args:
        client: Slack client
        channel_id: Channel to post to
        bot_name: Bot display name
        emoji_lookup: Dictionary mapping character names to emoji names
        character_cache: Character assignment cache
        thread_cache: Thread participants cache
        text: Plain text content (required for fallback)
        thread_ts: Thread timestamp (optional, for thread replies)
        blocks: Rich text blocks (optional, for formatted messages)
        user_id: User ID to track as participant
        action: Audit log action type (e.g., "ANONYMOUS_POST", "DM_FORWARD", "ANONYMOUS_REPLY")
        send_notifications_callback: Callback function to send thread notifications (to avoid circular imports)

    Returns:
        Response from chat.postMessage API

    Raises:
        Exception: If posting fails
    """
    # For thread replies, use thread_ts; for new messages, we'll use msg_ts after posting
    # We need to assign character before posting
    tracking_ts = thread_ts if thread_ts else f"new_msg_{user_id}_{channel_id}"

    # Store original text for notifications (before adding character prefix)
    original_text = text

    # Get or assign a character for this user in this thread
    character = character_cache.get_or_assign_character(tracking_ts, user_id)

    # Get emoji name for the character (if available)
    emoji_name = get_emoji_for_character(character, emoji_lookup)

    # Build character prefix for fallback text (only emoji + space)
    character_prefix_text = f":{emoji_name}: " if emoji_name else ""

    # If we have text but no blocks, convert to rich text blocks for emoji
    if text and not blocks:
        # Build prefix elements for rich text
        prefix_elements = []

        # Add emoji element if available
        if emoji_name:
            prefix_elements.append({"type": "emoji", "name": emoji_name})
            prefix_elements.append({"type": "text", "text": " "})

        # Parse the text to handle mentions, channels, links, etc.
        message_elements = parse_text_to_rich_text_elements(text)

        # Create rich text block with emoji and bold character prefix
        blocks = [
            {"type": "rich_text", "elements": [{"type": "rich_text_section", "elements": prefix_elements + message_elements}]}
        ]
        # Keep plain text with prefix for fallback/notifications
        text = character_prefix_text + text

    # Handle rich text blocks (when blocks are provided)
    elif blocks:
        # Build prefix elements for rich text (only emoji + space)
        prefix_elements = []

        # Add emoji element if available
        if emoji_name:
            prefix_elements.append({"type": "emoji", "name": emoji_name})
            prefix_elements.append({"type": "text", "text": " "})

        # Rich text blocks are structured - we need to prepend to the first text element
        modified_blocks = []
        prefix_added = False

        for block in blocks:
            if not prefix_added and "elements" in block:
                # This is a rich_text block with elements
                modified_block = block.copy()
                modified_block["elements"] = []

                for section in block["elements"]:
                    modified_section = section.copy()
                    if "elements" in section and not prefix_added:
                        # Prepend emoji and character to the first section
                        modified_section["elements"] = prefix_elements + section["elements"]
                        prefix_added = True
                    modified_block["elements"].append(modified_section)

                modified_blocks.append(modified_block)
            else:
                modified_blocks.append(block)

        blocks = modified_blocks
        # Update fallback text to include prefix
        if text:
            text = character_prefix_text + text

    # Prepare metadata to track the participant and character
    metadata = {"event_type": "anonymous_post", "event_payload": {"user_id": user_id, "character": character}}

    # Post the message
    result = client.chat_postMessage(
        channel=channel_id, thread_ts=thread_ts, text=text, blocks=blocks, username=bot_name, metadata=metadata
    )

    # Track the user as a participant
    msg_ts = result.get("ts")
    if msg_ts:
        # For thread replies, use thread_ts; for new messages, use msg_ts
        final_tracking_ts = thread_ts if thread_ts else msg_ts
        thread_cache.add_to_cache(final_tracking_ts, user_id)

        # If this was a new message, update character cache with the real timestamp
        if not thread_ts:
            character_cache.set_character(msg_ts, user_id, character)

    # ALWAYS audit log the anonymous message
    log_thread_ts = thread_ts if thread_ts else msg_ts
    full_message = text if text else "[rich text]"
    audit_log(action, user_id, channel_id, log_thread_ts, f"Character={character} | Message: {full_message}")

    # If this is a thread reply, send notifications to other participants
    # This ensures anonymous replies trigger notifications just like regular replies
    if thread_ts and msg_ts and send_notifications_callback:
        # Use the original text (without character prefix) for notifications
        notification_text = original_text if original_text else "[rich text]"
        send_notifications_callback(
            client,
            channel_id,
            thread_ts,
            user_id,
            notification_text,
            emoji_lookup,
            character_cache,
            thread_cache,
            is_anonymous_reply=True,
            replier_character=character,
        )

    return result
