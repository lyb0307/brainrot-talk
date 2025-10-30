"""Cache classes for thread participants and character assignments."""

import random
from collections import OrderedDict
from typing import Dict, List, Tuple

from .utils import audit_log


class ThreadParticipantsCache:
    """
    LRU cache for anonymous participants in threads.

    Keeps only the most recent 100 threads to prevent unbounded memory growth.
    """

    def __init__(self, max_threads: int = 100):
        self.cache: OrderedDict[str, List[str]] = OrderedDict()
        self.max_threads = max_threads

    def add_to_cache(self, thread_ts: str, user_id: str):
        """Add a user to the cache for a thread."""
        # If thread exists, move it to the end (most recently used)
        if thread_ts in self.cache:
            self.cache.move_to_end(thread_ts)
            if user_id not in self.cache[thread_ts]:
                self.cache[thread_ts].append(user_id)
                audit_log("PARTICIPANT_CACHED", user_id, "system", thread_ts, "Added to cache")
        else:
            # New thread - add it
            self.cache[thread_ts] = [user_id]
            audit_log("PARTICIPANT_CACHED", user_id, "system", thread_ts, "Added to cache")

            # If we've exceeded max_threads, remove the oldest (first) entry
            if len(self.cache) > self.max_threads:
                oldest_thread = next(iter(self.cache))
                del self.cache[oldest_thread]
                audit_log(
                    "DEBUG",
                    "system",
                    "system",
                    oldest_thread,
                    f"Evicted from cache (LRU), cache size: {len(self.cache)}",
                )

    def get_from_cache(self, thread_ts: str) -> List[str]:
        """Get participants from cache (may be None if not cached)."""
        if thread_ts in self.cache:
            # Move to end (most recently used)
            self.cache.move_to_end(thread_ts)
            return self.cache[thread_ts]
        return None

    def set_cache(self, thread_ts: str, participants: List[str]):
        """Set the full participant list for a thread."""
        # If thread exists, move it to the end (most recently used)
        if thread_ts in self.cache:
            self.cache.move_to_end(thread_ts)
        else:
            # If we've exceeded max_threads, remove the oldest (first) entry
            if len(self.cache) >= self.max_threads:
                oldest_thread = next(iter(self.cache))
                del self.cache[oldest_thread]
                audit_log(
                    "DEBUG",
                    "system",
                    "system",
                    oldest_thread,
                    f"Evicted from cache (LRU), cache size: {len(self.cache)}",
                )

        self.cache[thread_ts] = participants


class CharacterAssignmentCache:
    """
    LRU cache for character assignments per thread.

    Keeps only the most recent 100 threads to prevent unbounded memory growth.
    """

    def __init__(
        self,
        all_characters: List[str],
        fixed_character_assignments: Dict[str, str],
        reserved_characters: set,
        max_threads: int = 100,
    ):
        """
        Initialize the character assignment cache.

        Args:
            all_characters: List of all available character names
            fixed_character_assignments: Dict mapping user_id to character_name
            reserved_characters: Set of character names that are reserved (cannot be randomly assigned)
            max_threads: Maximum number of threads to cache
        """
        self.all_characters = all_characters
        self.fixed_character_assignments = fixed_character_assignments
        self.reserved_characters = reserved_characters

        # Maps (thread_ts, user_id) -> character_name
        self.cache: Dict[Tuple[str, str], str] = {}
        # Track which characters are used in each thread (for better distribution)
        self.thread_characters: Dict[str, List[str]] = {}
        # Track thread access order for LRU eviction
        self.thread_access: OrderedDict[str, bool] = OrderedDict()
        self.max_threads = max_threads

    def _mark_thread_accessed(self, thread_ts: str):
        """Mark a thread as recently accessed (move to end of LRU)."""
        if thread_ts in self.thread_access:
            self.thread_access.move_to_end(thread_ts)
        else:
            self.thread_access[thread_ts] = True

            # If we've exceeded max_threads, evict the oldest thread
            if len(self.thread_access) > self.max_threads:
                oldest_thread = next(iter(self.thread_access))
                self._evict_thread(oldest_thread)

    def _evict_thread(self, thread_ts: str):
        """Evict all data associated with a thread."""
        # Remove all character assignments for this thread
        keys_to_remove = [k for k in self.cache if k[0] == thread_ts]
        for key in keys_to_remove:
            del self.cache[key]

        # Remove thread character tracking
        if thread_ts in self.thread_characters:
            del self.thread_characters[thread_ts]

        # Remove from access tracking
        if thread_ts in self.thread_access:
            del self.thread_access[thread_ts]

        audit_log(
            "DEBUG",
            "system",
            "system",
            thread_ts,
            f"Evicted from character cache (LRU), cache size: {len(self.thread_access)} threads",
        )

    def get_or_assign_character(self, thread_ts: str, user_id: str) -> str:
        """
        Get the assigned character for a user in a thread, or assign a new one.

        Fixed character assignments always take priority across all threads.
        Reserved characters (assigned to specific users) cannot be randomly assigned.

        Returns the character name.
        """
        key = (thread_ts, user_id)

        # Mark thread as accessed (updates LRU)
        self._mark_thread_accessed(thread_ts)

        # Check if already assigned
        if key in self.cache:
            return self.cache[key]

        # Check if this user has a fixed character assignment
        if user_id in self.fixed_character_assignments:
            character = self.fixed_character_assignments[user_id]

            # Cache the assignment
            self.cache[key] = character

            # Track usage in thread
            if thread_ts not in self.thread_characters:
                self.thread_characters[thread_ts] = []
            if character not in self.thread_characters[thread_ts]:
                self.thread_characters[thread_ts].append(character)

            audit_log("DEBUG", user_id, "system", thread_ts, f"Assigned FIXED character: {character}")

            return character

        # Assign a new character (exclude reserved characters)
        # Get already used characters in this thread
        used_in_thread = self.thread_characters.get(thread_ts, [])

        # Build available pool: exclude used in thread AND exclude reserved characters
        available = [
            c for c in self.all_characters if c not in used_in_thread and c not in self.reserved_characters
        ]

        # If all non-reserved characters are used, pick from non-reserved only
        if not available:
            available = [c for c in self.all_characters if c not in self.reserved_characters]

        # If somehow still no available (shouldn't happen unless all chars are reserved)
        if not available:
            audit_log(
                "ERROR",
                user_id,
                "system",
                thread_ts,
                "No available characters! All characters may be reserved.",
            )
            # Fallback: use ANY character as last resort
            available = self.all_characters

        # Randomly select
        character = random.choice(available)

        # Cache the assignment
        self.cache[key] = character

        # Track usage in thread
        if thread_ts not in self.thread_characters:
            self.thread_characters[thread_ts] = []
        if character not in self.thread_characters[thread_ts]:
            self.thread_characters[thread_ts].append(character)

        audit_log("DEBUG", user_id, "system", thread_ts, f"Assigned character: {character}")

        return character

    def set_character(self, thread_ts: str, user_id: str, character: str):
        """Explicitly set a character assignment (used when restoring from metadata)."""
        key = (thread_ts, user_id)

        # Mark thread as accessed (updates LRU)
        self._mark_thread_accessed(thread_ts)

        self.cache[key] = character

        # Track usage in thread
        if thread_ts not in self.thread_characters:
            self.thread_characters[thread_ts] = []
        if character not in self.thread_characters[thread_ts]:
            self.thread_characters[thread_ts].append(character)
