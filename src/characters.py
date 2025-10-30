"""Character and emoji management for anonymous posting."""

import json
from typing import Dict


def load_characters():
    """
    Load all brainrot characters from characters_list.json.

    Returns a list of character names.
    """
    with open("characters_list.json", "r") as f:
        characters_data = json.load(f)

    # Combine all characters into a single list
    return [
        char["name"]
        for char in characters_data["top5_characters"] + characters_data["well_known_characters"]
        if char.get("name")
    ]


def load_emoji_mappings():
    """
    Load character-to-emoji mappings from emoji_mapping.json.

    Returns a dictionary mapping character names (lowercase) to emoji names.
    """
    with open("emoji_mapping.json", "r") as f:
        emoji_mappings = json.load(f)

    # Create character-to-emoji lookup dictionary (case-insensitive)
    return {mapping["character_name"].lower(): mapping["emoji_name"] for mapping in emoji_mappings}


def get_emoji_for_character(character_name: str, emoji_lookup: Dict[str, str]) -> str:
    """
    Get the Slack emoji name for a character name.

    Args:
        character_name: Name of the character
        emoji_lookup: Dictionary mapping character names to emoji names

    Returns:
        Emoji name (e.g., "anpali_babbel") or empty string if not found.
        Uses case-insensitive matching for robustness.
    """
    return emoji_lookup.get(character_name.lower(), "")
