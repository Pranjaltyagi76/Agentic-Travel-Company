"""Append-only log of past trips, used by the memory agent for recall.

Backed by a JSON file rather than SQLite because it's small and hand-readable.
That makes it the weakest store in the app, so it's defensive on three fronts:

- **Locking.** Research agents run in parallel worker threads, so the
  read-modify-write in add_trip_memory is guarded; without it concurrent
  appends silently drop each other.
- **Corruption.** A truncated or hand-edited file returns an empty history
  instead of raising, so a bad file degrades recall rather than breaking runs.
- **Growth.** Kept to the most recent MAX_ENTRIES trips; this file is read in
  full on every single run, so unbounded growth is a latency leak.

Writes are atomic (temp file + replace) so an interrupted write can't leave a
half-written file behind.
"""

import json
import os
import tempfile
import threading

from config.logging_config import get_logger
from config.paths import COMPANY_MEMORY_FILE

logger = get_logger(__name__)

MEMORY_FILE = COMPANY_MEMORY_FILE

# The memory agent loads every entry on each run, so this caps read cost as
# much as disk use. Oldest entries are dropped first.
MAX_ENTRIES = 500

_lock = threading.RLock()


def load_memory():
    """Every remembered trip, oldest first. Never raises."""
    if not os.path.exists(MEMORY_FILE):
        return []

    try:
        with open(MEMORY_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError) as exc:
        # Malformed or unreadable: recall degrades to empty, the run continues.
        logger.warning("Company memory unreadable (%s); starting empty.", exc)
        return []

    if not isinstance(data, list):
        logger.warning("Company memory is not a list; ignoring its contents.")
        return []

    return data


def save_memory(memory):
    """Write the trip list atomically, trimmed to MAX_ENTRIES."""
    memory = list(memory or [])[-MAX_ENTRIES:]

    directory = os.path.dirname(MEMORY_FILE) or "."

    try:
        os.makedirs(directory, exist_ok=True)

        # Write to a sibling temp file, then swap it in. os.replace is atomic
        # on both POSIX and Windows, so readers never see a partial file.
        handle, temp_path = tempfile.mkstemp(
            dir=directory,
            prefix=".company_memory-",
            suffix=".tmp",
        )
        try:
            with os.fdopen(handle, "w", encoding="utf-8") as file:
                json.dump(memory, file, indent=4)
            os.replace(temp_path, MEMORY_FILE)
        except BaseException:
            # Don't leave the temp file behind if the write or swap failed.
            try:
                os.unlink(temp_path)
            except OSError:
                pass
            raise
    except OSError as exc:
        # Persistence is best-effort; losing recall must not fail a trip.
        logger.warning("Could not persist company memory (%s).", exc)


def add_trip_memory(destination, budget, approved, comments):

    # Read-modify-write has to be atomic: the research agents run in parallel
    # threads, so an unguarded append loses whichever write lands second.
    with _lock:
        memory = load_memory()

        memory.append(
            {
                "destination": destination,
                "budget": budget,
                "approved": approved,
                "comments": comments,
            }
        )

        save_memory(memory)


def get_destination_history(destination):
    """Past trips to one destination.

    Entries are tolerated without a "destination" key — the file is
    hand-editable, and a missing key shouldn't take down the memory agent.
    """
    return [
        item
        for item in load_memory()
        if isinstance(item, dict) and item.get("destination") == destination
    ]
