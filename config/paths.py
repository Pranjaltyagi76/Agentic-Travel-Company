"""Where the app keeps its mutable state.

Everything that survives a run — checkpoints, the tool cache, saved trips,
company memory, logs, exported plans — lives under one directory so a
container can mount a single volume and keep it all. Defaults to the project
root, which preserves the original layout for local development.

With DATABASE_URL set, all of these except logs and exported plans live in
Postgres instead (see config/database.py) and these files go unused.

Set DATA_DIR to relocate:

    docker run -v travel-data:/data -e DATA_DIR=/data ...

Without it, a container restart discards every saved trip and paused run.
"""

import os

from dotenv import load_dotenv

load_dotenv()

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

DATA_DIR = os.path.abspath(
    os.getenv("DATA_DIR") or _PROJECT_ROOT
)


def data_path(*parts):
    """Absolute path inside DATA_DIR, creating parent directories as needed."""
    path = os.path.join(DATA_DIR, *parts)

    parent = os.path.dirname(path)
    if parent:
        try:
            os.makedirs(parent, exist_ok=True)
        except OSError:
            # Best-effort: callers already tolerate an unwritable location.
            pass

    return path


# Canonical locations. Import these rather than hardcoding filenames, so a
# single DATA_DIR moves the whole set together.
CHECKPOINTS_DB = data_path("checkpoints.sqlite")
CACHE_DB = data_path("cache.sqlite")
TRIPS_DB = data_path("trips.sqlite")
COMPANY_MEMORY_DB = data_path("company_memory.sqlite")
RUNS_DB = data_path("runs.sqlite")
LOG_DIR = data_path("logs")
TRAVEL_PLANS_DIR = data_path("travel_plans")
