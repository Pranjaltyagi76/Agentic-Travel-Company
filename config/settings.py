from dotenv import (
    load_dotenv
)

import os

load_dotenv()

TAVILY_API_KEY = os.getenv(
    "TAVILY_API_KEY"
)

OPENWEATHER_API_KEY = os.getenv(
    "OPENWEATHER_API_KEY"
)

# Amadeus Self-Service (real flight & hotel data). Optional: when unset, the
# flight/hotel tools fall back to their Tavily/LLM search.
AMADEUS_API_KEY = os.getenv(
    "AMADEUS_API_KEY"
)

AMADEUS_API_SECRET = os.getenv(
    "AMADEUS_API_SECRET"
)

# "test" (free, limited data) or "production" (requires Amadeus approval).
AMADEUS_HOSTNAME = os.getenv(
    "AMADEUS_HOSTNAME",
    "test"
)