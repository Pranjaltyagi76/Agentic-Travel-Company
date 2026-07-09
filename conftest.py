"""Pytest bootstrap: make the test run hermetic.

- Ensure the project root is importable.
- Provide dummy API keys BEFORE any agent/config import so constructing the
  LLM/tool clients never requires real credentials or network access.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("GROQ_API_KEY", "test-dummy-groq-key")
os.environ.setdefault("TAVILY_API_KEY", "test-dummy-tavily-key")
os.environ.setdefault("OPENWEATHER_API_KEY", "test-dummy-weather-key")
