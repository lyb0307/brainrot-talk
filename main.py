#!/usr/bin/env python3
"""
Brainrot Talk - Anonymous Slack Bot
Allows users to send anonymous messages via slash command and DMs.
"""

import os
from dotenv import load_dotenv
from slack_bolt import App
from slack_bolt.adapter.socket_mode import SocketModeHandler

from src.cache import CharacterAssignmentCache, ThreadParticipantsCache
from src.characters import load_characters, load_emoji_mappings
from src.config import (
    get_allowed_channels,
    get_bot_name,
    get_dm_forward_channel,
    get_fixed_character_assignments,
    get_reserved_characters,
    validate_env,
)
from src.handlers.actions import (
    handle_message_shortcut,
    handle_reply_button,
    handle_reply_modal_submission,
)
from src.handlers.commands import handle_anonymous_command
from src.handlers.events import handle_message_events
from src.notifications import send_thread_notifications
from src.utils import audit_log

# Load environment variables
load_dotenv()

# Validate environment variables
validate_env()

# Load configuration
BOT_NAME = get_bot_name()
ALLOWED_CHANNELS = get_allowed_channels()
DM_FORWARD_CHANNEL = get_dm_forward_channel()
FIXED_CHARACTER_ASSIGNMENTS = get_fixed_character_assignments()
RESERVED_CHARACTERS = get_reserved_characters()

# Load character and emoji data
ALL_CHARACTERS = load_characters()
EMOJI_LOOKUP = load_emoji_mappings()

# Initialize caches
thread_cache = ThreadParticipantsCache()
character_cache = CharacterAssignmentCache(
    all_characters=ALL_CHARACTERS,
    fixed_character_assignments=FIXED_CHARACTER_ASSIGNMENTS,
    reserved_characters=RESERVED_CHARACTERS,
)

# Initialize the Slack app
app = App(token=os.environ.get("SLACK_BOT_TOKEN"))


# ============================================================================
# Register Command Handlers
# ============================================================================


@app.command("/brainrot")
def _handle_anonymous_command(ack, command, client):
    """Wrapper to pass dependencies to command handler."""
    handle_anonymous_command(
        ack,
        command,
        client,
        BOT_NAME,
        ALLOWED_CHANNELS,
        EMOJI_LOOKUP,
        character_cache,
        thread_cache,
        send_thread_notifications,
    )


# ============================================================================
# Register Event Handlers
# ============================================================================


@app.event("message")
def _handle_message_events(event, client, say):
    """Wrapper to pass dependencies to event handler."""
    handle_message_events(
        event,
        client,
        DM_FORWARD_CHANNEL,
        BOT_NAME,
        EMOJI_LOOKUP,
        character_cache,
        thread_cache,
        send_thread_notifications,
    )


# ============================================================================
# Register Action Handlers
# ============================================================================


@app.action("reply_to_thread")
def _handle_reply_button(ack, body, client):
    """Wrapper to pass dependencies to button handler."""
    handle_reply_button(ack, body, client)


@app.view("anonymous_reply_modal")
def _handle_reply_modal_submission(ack, body, client, view):
    """Wrapper to pass dependencies to modal submission handler."""
    handle_reply_modal_submission(
        ack,
        body,
        client,
        view,
        BOT_NAME,
        EMOJI_LOOKUP,
        character_cache,
        thread_cache,
        send_thread_notifications,
    )


@app.shortcut("reply_anonymously_shortcut")
def _handle_message_shortcut(ack, shortcut, client):
    """Wrapper to pass dependencies to shortcut handler."""
    handle_message_shortcut(ack, shortcut, client, ALLOWED_CHANNELS)


# ============================================================================
# Main Entry Point
# ============================================================================

if __name__ == "__main__":
    # Start the app
    print(f"🧠 {BOT_NAME} bot is starting fr fr...")
    audit_log("SYSTEM", "system", "system", None, f"{BOT_NAME} bot starting")

    handler = SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"])
    handler.start()
