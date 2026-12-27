"""Where the app keeps its mutable state.

Without DATABASE_URL, everything that survives a run — checkpoints, the
tool cache, saved trips, company memory — is kept in SQLite files under one
directory, with the logs. That's for local development; it defaults to the
project root, and DATA_DIR moves it.

With DATABASE_URL set, as on Vercel, all of it except the logs lives in
Postgres instead (see config/database.py) and these files go unused.
"""

import os

from dotenv import load_dotenv

load_dotenv()

_PROJECT_ROOT = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

# On Vercel only /tmp is writable. Everything that matters is in Postgres
# there, so this holds nothing but scratch files.
DATA_DIR = os.path.abspath(
    os.getenv("DATA_DIR") or ("/tmp" if os.getenv("VERCEL") else _PROJECT_ROOT)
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
