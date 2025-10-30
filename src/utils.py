"""Utility functions for the bot."""

import re
from datetime import datetime
from typing import List


def audit_log(action: str, user_id: str, channel: str, thread_ts: str = None, details: str = ""):
    """
    Log actions to stdout for audit purposes.

    Args:
        action: Action type (e.g., "ANONYMOUS_POST", "ERROR", "DEBUG")
        user_id: User ID performing the action
        channel: Channel ID where action occurred
        thread_ts: Thread timestamp (optional)
        details: Additional details about the action
    """
    timestamp = datetime.now().isoformat()
    thread_info = f" | thread={thread_ts}" if thread_ts else ""
    print(f"[AUDIT] {timestamp} | {action} | user={user_id} | channel={channel}{thread_info} | {details}")


def send_ephemeral_error(client, channel: str, user: str, message: str, context: str = ""):
    """
    Send an ephemeral error message to a user, with error handling.

    Args:
        client: Slack client
        channel: Channel ID
        user: User ID
        message: Error message to display
        context: Context for audit logging if sending fails
    """
    try:
        client.chat_postEphemeral(channel=channel, user=user, text=message)
    except Exception as e:
        audit_log("ERROR", user, channel, None, f"Failed to send ephemeral message ({context}): {e}")


def parse_text_to_rich_text_elements(text: str) -> List[dict]:
    """
    Parse plain text with Slack mrkdwn and markdown formatting into rich text elements.

    Handles:
    - Slack emojis: :emoji_name:
    - User mentions: <@U123|username> or <@U123>
    - Channel mentions: <#C123|channel-name> or <#C123>
    - Links: <https://example.com|text> or <https://example.com>
    - Special mentions: <!everyone>, <!channel>, <!here>
    - Markdown formatting: `code`, *bold*, _italic_, ~strikethrough~

    Args:
        text: Plain text with formatting

    Returns:
        List of rich text elements
    """
    elements = []

    # Combined pattern to match all special formatting
    # Priority order: code (backticks), then Slack special elements, then emojis, then markdown formatting
    pattern = r'(`[^`]+`)|(<(?:!(?:everyone|channel|here)|@U[A-Z0-9]+|#C[A-Z0-9]+|https?://[^|>]+)(?:\|([^>]+))?>)|(:[a-zA-Z0-9_+-]+:)|(\*[^*]+\*)|(_[^_]+_)|(~[^~]+~)'

    last_end = 0

    for match in re.finditer(pattern, text):
        # Add any text before this match
        if match.start() > last_end:
            plain_text = text[last_end:match.start()]
            if plain_text:
                elements.append({"type": "text", "text": plain_text})

        # Determine which group matched
        if match.group(1):  # Backtick code: `text`
            code_text = match.group(1)[1:-1]  # Remove backticks
            elements.append({"type": "text", "text": code_text, "style": {"code": True}})

        elif match.group(2):  # Slack special element
            full_element = match.group(2)
            identifier = full_element[1:-1]  # Remove < and >

            # Check if there's a label after |
            if "|" in identifier:
                identifier, label = identifier.split("|", 1)
            else:
                label = None

            # User mention: <@U123> or <@U123|username>
            if identifier.startswith("@U"):
                user_id = identifier[1:]  # Remove @ prefix
                elements.append({"type": "user", "user_id": user_id})

            # Channel mention: <#C123> or <#C123|channel-name>
            elif identifier.startswith("#C"):
                channel_id = identifier[1:]  # Remove # prefix
                elements.append({"type": "channel", "channel_id": channel_id})

            # Special mentions: <!everyone>, <!channel>, <!here>
            elif identifier.startswith("!"):
                special = identifier[1:]  # Remove ! prefix
                elements.append({"type": "broadcast", "range": special})

            # Links: <https://example.com> or <https://example.com|text>
            elif identifier.startswith("http"):
                if label:
                    # Link with custom text
                    elements.append({"type": "link", "url": identifier, "text": label})
                else:
                    # Plain URL
                    elements.append({"type": "link", "url": identifier})

        elif match.group(4):  # Emoji: :emoji_name:
            emoji_text = match.group(4)[1:-1]  # Remove colons
            elements.append({"type": "emoji", "name": emoji_text})

        elif match.group(5):  # Bold: *text*
            bold_text = match.group(5)[1:-1]  # Remove asterisks
            elements.append({"type": "text", "text": bold_text, "style": {"bold": True}})

        elif match.group(6):  # Italic: _text_
            italic_text = match.group(6)[1:-1]  # Remove underscores
            elements.append({"type": "text", "text": italic_text, "style": {"italic": True}})

        elif match.group(7):  # Strikethrough: ~text~
            strike_text = match.group(7)[1:-1]  # Remove tildes
            elements.append({"type": "text", "text": strike_text, "style": {"strike": True}})

        last_end = match.end()

    # Add any remaining text after the last match
    if last_end < len(text):
        remaining_text = text[last_end:]
        if remaining_text:
            elements.append({"type": "text", "text": remaining_text})

    # If no special formatting found, return plain text element
    if not elements:
        elements.append({"type": "text", "text": text})

    return elements
