"""Configuration loading for Brainrot Talk bot."""

import os
import yaml


def load_config():
    """Load bot configuration from config.yaml."""
    with open("config.yaml", "r") as f:
        return yaml.safe_load(f)


def get_bot_name():
    """Get bot name from config."""
    return load_config()["bot_name"]


def get_allowed_channels():
    """Get set of allowed channel IDs from config."""
    return set(load_config()["allowed_channels"])


def get_dm_forward_channel():
    """Get DM forward channel ID from config."""
    return load_config()["dm_forward_channel"]


def get_fixed_character_assignments():
    """Get fixed character assignments (user_id -> character_name) from config."""
    config = load_config()
    return config.get("fixed_character_assignments", {}) or {}


def get_reserved_characters():
    """Get set of reserved characters (cannot be randomly assigned)."""
    return set(get_fixed_character_assignments().values())


# Validate environment variables
def validate_env():
    """Validate required environment variables are present."""
    if not os.environ.get("SLACK_BOT_TOKEN"):
        raise ValueError("SLACK_BOT_TOKEN not found in environment")

    if not os.environ.get("SLACK_APP_TOKEN"):
        raise ValueError("SLACK_APP_TOKEN not found in environment")
