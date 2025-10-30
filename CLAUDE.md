# Project Memory: Brainrot Talk

## Project Overview
An anonymous messaging bot for Slack that allows users to post messages anonymously via slash commands and DMs. Uses Slack WebSocket API (Socket Mode) to avoid needing a server.

## Technology Stack
- Python 3.13+
- uv package manager (NOT pip)
- slack-bolt for Slack integration
- Socket Mode for WebSocket connections
- YAML for configuration

## Key Architecture Decisions

### Thread Monitoring System
The bot implements a sophisticated thread notification system:
1. When users post anonymously to a thread, they are tracked using message metadata
2. When anyone replies to a tracked thread, ALL anonymous participants (except the replier) receive DM notifications
3. Notifications include a "Reply Anonymously" button for easy continued participation
4. This ensures anonymous conversations can continue organically

### Anonymous Reply Methods
Users can reply anonymously to threads in three ways:
1. **Slash Command**: `/brainrot [message]` in a thread
2. **Notification Button**: Click "Reply Anonymously" button in thread notification DMs
3. **Message Shortcut**: Right-click any message → "Reply Anonymously" from context menu

### Data Storage
- Thread participation: Stored in message metadata (invisible to users)
- Character assignments: Stored in message metadata and cached in-memory
- In-memory caches:
  - `ThreadParticipantsCache`: Fast lookups of thread participants
  - `CharacterAssignmentCache`: Character assignments per (thread, user) pair
- Metadata format:
  ```json
  {
    "event_type": "anonymous_post",
    "event_payload": {
      "user_id": "U12345",
      "character": "Tralalero Tralala"
    }
  }
  ```

### Centralized Message Posting
All anonymous messages are posted through the `post_anonymous_message()` function, which:
1. **Assigns character** - Fixed or random character based on user/thread
2. **Adds emoji** - Prepends character emoji as rich text element
3. **Adds metadata** - Includes user_id and character in every message
4. **Tracks participants** - Caches participants automatically
5. **Logs to audit** - EVERY anonymous message is automatically logged
6. Handles both plain text and rich text (blocks)
7. Works for both new messages and thread replies

This design ensures consistency and makes it impossible to forget character assignment, metadata, tracking, or logging when adding new features.

**IMPORTANT**: The function ALWAYS performs character assignment, emoji addition, and audit logging internally. Never add duplicate logic in callers.

### Character Assignment System
The bot assigns random character names to anonymous users with sophisticated logic:

**Character Sources:**
- `characters_list.json` - Contains 65 "brainrot" characters from Italian Brainrot wiki
  - 8 top5_characters (most popular)
  - 57 well_known_characters (popular/well-known)

**Assignment Logic (in `CharacterAssignmentCache.get_or_assign_character()`):**
1. **Cache Check**: If user already has a character in this thread, return it
2. **Fixed Assignments**: Check if user has a fixed character assignment (from config)
   - Fixed characters are ALWAYS assigned to the same user across all threads
   - These characters are "reserved" and cannot be randomly assigned to others
3. **Random Assignment** (for non-fixed users):
   - Prefer characters not yet used in the current thread (better distribution)
   - Exclude all reserved/fixed characters from the pool
   - If all non-reserved characters are used, reuse from non-reserved pool
   - Each user gets a different character per thread (unless they have a fixed one)

**Fixed Character Assignments:**
- Configured in `config.yaml` under `fixed_character_assignments`
- Format: `user_id: "Character Name"`
- Example:
  ```yaml
  fixed_character_assignments:
    U07DUU57KBK: "Tralalero Tralala"
  ```
- Reserved characters cannot be assigned to anyone else
- Audit logs show "Assigned FIXED character" for these users

### Emoji Integration
Each character has a matching custom Slack emoji for visual identity:

**Emoji Sources:**
- `emoji_mapping.json` - Maps character names to emoji names (67 characters)
- Format: `{"character_name": "...", "emoji_name": "...", "filename": "..."}`
- Case-insensitive matching for robustness

**Emoji Rendering:**
- **Rich Text Blocks**: Emojis are rendered as separate elements with `type: "emoji"`
  ```json
  {"type": "emoji", "name": "tralalero_tralala"}
  ```
- **Markdown Text** (notifications): Uses `:emoji_name:` format
- **Display Format**: 🎭 **[Character Name]:** message text
  - Emoji renders as uploaded custom Slack emoji image
  - Character name is bold
  - Fallback text includes emoji for notifications

**Implementation:**
- `EMOJI_LOOKUP` dictionary: Maps character names to emoji names
- `get_emoji_for_character()`: Returns emoji name for a character
- `post_anonymous_message()`: Automatically prepends emoji and character to all messages

### Configuration
- `config.yaml` - Bot configuration (gitignored, has .example version)
  - `bot_name`: Display name for the bot
  - `allowed_channels`: List of channel IDs where /brainrot works
  - `dm_forward_channel`: Where DMs are forwarded
  - `fixed_character_assignments`: Map of user_id to fixed character names (optional)
- `.env` - Slack tokens (gitignored, has .example version)
  - `SLACK_BOT_TOKEN` (xoxb-...)
  - `SLACK_APP_TOKEN` (xapp-...) for Socket Mode

## Code Structure

The codebase is organized into a modular structure for better maintainability:

```
anonymous-bot/
├── main.py                      # Entry point (145 lines)
└── src/
    ├── config.py               # Configuration loading (46 lines)
    ├── characters.py           # Character & emoji management (49 lines)
    ├── cache.py                # Cache classes (234 lines)
    ├── utils.py                # Utilities (136 lines)
    ├── message_posting.py      # Core message posting (227 lines)
    ├── notifications.py        # Thread notifications (130 lines)
    └── handlers/
        ├── commands.py         # Slash command handlers (49 lines)
        ├── events.py           # Event handlers (97 lines)
        └── actions.py          # Interactive handlers (138 lines)
```

### Module Descriptions

**main.py** - Minimal entry point
- Loads configuration and initializes caches
- Registers Slack event/command/action handlers
- Starts Socket Mode handler
- Passes dependencies to handler functions

**src/config.py** - Configuration management
- `load_config()`: Load bot configuration from config.yaml
- `get_bot_name()`, `get_allowed_channels()`, `get_dm_forward_channel()`: Config accessors
- `get_fixed_character_assignments()`, `get_reserved_characters()`: Character config
- `validate_env()`: Validate required environment variables

**src/characters.py** - Character and emoji data
- `load_characters()`: Load 65 brainrot characters from characters_list.json
- `load_emoji_mappings()`: Load character-to-emoji mappings from emoji_mapping.json
- `get_emoji_for_character()`: Get emoji name for a character (case-insensitive)

**src/cache.py** - In-memory caching
- `ThreadParticipantsCache`: LRU cache for thread participants (max 100 threads)
  - `add_to_cache()`, `get_from_cache()`, `set_cache()`
- `CharacterAssignmentCache`: LRU cache for character assignments (max 100 threads)
  - `get_or_assign_character()`: Main assignment logic (fixed/random/cached)
  - `set_character()`: Explicitly set character (for restoring from metadata)
  - Tracks character usage per thread for better distribution

**src/utils.py** - Utility functions
- `audit_log()`: Logs all actions to stdout for auditing
- `send_ephemeral_error()`: Send ephemeral error messages with error handling
- `parse_text_to_rich_text_elements()`: Parse mrkdwn/markdown to rich text elements
  - Handles Slack emojis (`:emoji_name:`), user/channel mentions, links, special mentions, and markdown formatting
  - Converts plain text with formatting into rich text elements for Slack API
  - Pattern: `(:[a-zA-Z0-9_+-]+:)` matches emoji names and converts to `{"type": "emoji", "name": "emoji_name"}`

**src/message_posting.py** - Core message posting
- `fetch_thread_participants()`: Fetch participants from message metadata, restore character assignments
- **`post_anonymous_message()`**: **Central function for posting all anonymous messages**
  - Assigns character (fixed or random)
  - Adds emoji to message (as rich text element)
  - Adds metadata with user_id and character
  - Tracks participants automatically
  - Logs to audit automatically
  - Triggers notifications via callback (to avoid circular imports)

**src/notifications.py** - Thread notification system
- `send_thread_notifications()`: Send DM notifications to thread participants
  - Includes emoji in notification messages
  - Embeds thread link in "thread" text
  - Adds "Reply Anonymously" button

**src/handlers/commands.py** - Slash command handlers
- `handle_anonymous_command()`: `/brainrot` slash command handler
  - Validates channel and message text
  - Posts anonymous message via `post_anonymous_message()`

**src/handlers/events.py** - Event handlers
- `handle_message_events()`: Routes DM and channel message events
- `handle_dm()`: DM forwarding logic
- `handle_channel_message()`: Thread monitoring and notification trigger

**src/handlers/actions.py** - Interactive handlers
- `build_anonymous_reply_modal()`: Shared modal builder with rich text input
- `handle_reply_button()`: Interactive button handler
- `handle_reply_modal_submission()`: Modal submission handler with rich text parsing
- `handle_message_shortcut()`: Message shortcut handler

## Data Files

The bot uses three JSON files for configuration and character data:

### characters_list.json
- **Purpose**: List of 65 brainrot characters from Italian Brainrot wiki
- **Structure**:
  ```json
  {
    "top5_characters": [{"name": "...", "wiki_url": "...", "image_url": "..."}],
    "well_known_characters": [{"name": "...", "wiki_url": "...", "image_url": "..."}],
    "metadata": {"source": "...", "fetched_date": "...", "total_characters": 65}
  }
  ```
- **Fetching**: Use `fetch_characters.py` to fetch latest characters from wiki
- **Location**: Root directory, committed to git

### emoji_mapping.json
- **Purpose**: Maps character names to Slack emoji names
- **Structure**:
  ```json
  [
    {"character_name": "Tralalero Tralala", "emoji_name": "tralalero_tralala", "filename": "tralalero_tralala.png"},
    ...
  ]
  ```
- **Usage**: Used by `get_emoji_for_character()` for case-insensitive emoji lookup
- **Emoji Upload**: Use `upload_slack_emojis.py` to bulk upload character emojis to Slack
- **Location**: Root directory, committed to git

### config.yaml
- **Purpose**: Bot configuration (NOT committed - use config.yaml.example as template)
- **Structure**:
  ```yaml
  bot_name: "Brainrot Talk"
  allowed_channels: ["C01234ABCDE"]
  dm_forward_channel: "C01234ABCDE"
  fixed_character_assignments:
    U07DUU57KBK: "Tralalero Tralala"
  ```
- **Location**: Root directory, gitignored

## Common Issues & Solutions

### "Sending messages to this app has been turned off"
**Problem**: Users can't DM the bot
**Solution**: Enable Messages Tab in Slack App settings:
1. Go to App Home in Slack API settings
2. Under "Show Tabs", enable "Allow users to send Slash commands and messages from the messages tab"
3. Make sure Messages Tab is enabled

### Message Shortcut Setup
**To enable the "Reply Anonymously" message shortcut:**
1. Go to Slack App settings → **Interactivity & Shortcuts**
2. Scroll to "Shortcuts" section and click **Create New Shortcut**
3. Select **"On messages"** (not global shortcut)
4. Configure the shortcut:
   - **Name**: `Reply Anonymously`
   - **Short Description**: `Reply to this thread anonymously`
   - **Callback ID**: `reply_anonymously_shortcut`
5. Click **Create**
6. Save changes

**Usage**: Users can now right-click any message in allowed channels and select "Reply Anonymously" from the context menu.

### Rich Text Input in Modal
The anonymous reply modal supports rich text formatting:
- **Bold**, *italic*, ~strikethrough~
- Bulleted and numbered lists
- Code blocks and inline code
- Links and mentions
- Emojis (both standard Slack emojis and custom workspace emojis using `:emoji_name:` syntax)

This applies to all three reply methods (slash command modal, button modal, and shortcut modal).

**Note**: User-typed Slack emojis in slash commands are parsed by `parse_text_to_rich_text_elements()` which converts `:emoji_name:` syntax into proper rich text emoji elements. This ensures emojis render correctly in anonymous messages.

### Required Slack Scopes
**Bot Token Scopes:**
- `chat:write` - Post messages
- `commands` - Slash commands
- `im:history`, `im:read`, `im:write` - DM handling
- `channels:history`, `channels:read` - Thread monitoring

**Event Subscriptions:**
- `message.channels` - Monitor thread replies
- `message.im` - Receive DMs

**App-Level Token:**
- `connections:write` - Socket Mode WebSocket connection

## User Preferences
- Always ask for clarification on unclear requirements before making assumptions
- Create detailed plans before implementation
- Use uv for all package management (not pip)
- Prefer latest Slack SDK and APIs

## Audit Logging
All actions logged to stdout with format:
```
[AUDIT] timestamp | ACTION | user=USER_ID | channel=CHANNEL_ID | thread=THREAD_TS | details
```

Actions:
- `SYSTEM` - Bot startup and system events
- **`ANONYMOUS_POST`** - Message posted via /brainrot command (logged by `post_anonymous_message()`)
- `ANONYMOUS_REJECTED` - /brainrot command rejected (wrong channel)
- **`DM_FORWARD`** - DM forwarded to designated channel (logged by `post_anonymous_message()`)
- `THREAD_REPLY_NOTIFICATION` - Notification sent to thread participant
- `REPLY_MODAL_OPENED` - Modal opened from button click
- `SHORTCUT_REPLY_MODAL_OPENED` - Modal opened from message shortcut
- `SHORTCUT_REJECTED` - Message shortcut rejected (wrong channel)
- **`ANONYMOUS_REPLY`** - Anonymous reply posted from modal (logged by `post_anonymous_message()`)
- `PARTICIPANT_CACHED` - User added to thread participant cache
- `DEBUG` - Debug information including:
  - `Assigned character: [name]` - Random character assigned
  - `Assigned FIXED character: [name]` - Fixed character assigned (from config)
  - Thread participant fetch/cache operations
- `ERROR` - Error occurred

**Note**: All anonymous message actions (ANONYMOUS_POST, DM_FORWARD, ANONYMOUS_REPLY) are automatically logged by the `post_anonymous_message()` function with character information. This ensures no anonymous message can be posted without being logged. Fixed character assignments are explicitly marked in DEBUG logs.

## Code Organization Notes

### Modular Refactoring (October 2024)
The codebase was refactored from a single 1,122-line main.py file into a modular structure:

**Benefits:**
- **Better organization** - Each file has single, clear responsibility
- **Code reuse** - Created helper functions like `send_ephemeral_error()` to eliminate duplication
- **Maintainability** - Files are now 46-234 lines each (vs 1,122 in one file)
- **Testability** - Individual components can be tested in isolation
- **Readability** - Clear imports show dependencies between modules

**Key design decisions:**
- Used callback pattern for `post_anonymous_message()` to avoid circular imports with notifications
- Handler functions receive dependencies as parameters (dependency injection pattern)
- Main.py acts as composition root, wiring up all dependencies
- All functionality preserved - no breaking changes to external interfaces

**Import structure:**
- `main.py` imports from all modules (composition root)
- `src/handlers/*` import from core modules (`config`, `utils`, `message_posting`, etc.)
- `src/message_posting.py` uses callback to trigger notifications (avoids circular dependency)
- `src/cache.py` only imports from `utils` (minimal dependencies)
