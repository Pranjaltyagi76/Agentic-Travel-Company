"""Central logging setup.

Use `get_logger(__name__)` instead of print(). Logs go to both the console
and a rotating file under logs/, so agent activity and swallowed failures are
diagnosable after the fact.
"""

import logging
import os
from logging.handlers import RotatingFileHandler

from config.paths import LOG_DIR as _LOG_DIR

_configured = False


def _configure():
    global _configured
    if _configured:
        return

    try:
        os.makedirs(_LOG_DIR, exist_ok=True)
    except OSError:
        pass

    root = logging.getLogger("travel")
    root.setLevel(logging.INFO)
    root.propagate = False

    fmt = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s: %(message)s"
    )

    console = logging.StreamHandler()
    console.setFormatter(fmt)
    root.addHandler(console)

    try:
        file_handler = RotatingFileHandler(
            os.path.join(_LOG_DIR, "travel.log"),
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8"
        )
        file_handler.setFormatter(fmt)
        root.addHandler(file_handler)
    except OSError:
        # File logging is best-effort; console logging still works.
        pass

    _configured = True


def get_logger(name):
    _configure()
    short = name.split(".")[-1]
    return logging.getLogger(f"travel.{short}")
