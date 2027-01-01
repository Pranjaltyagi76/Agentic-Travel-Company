"""Copy the site's settings from .env to the linked Vercel project.

    .venv\\Scripts\\python scripts\\push_env_to_vercel.py

Run it again after changing a key in .env. Values go to Vercel through the
Vercel CLI's standard input and are stored as Sensitive, so they are never
printed or shown in Vercel's dashboard. If .env has no CRON_SECRET, a random
one is made and added to .env first.
"""

import pathlib
import secrets
import subprocess
import sys

from dotenv import dotenv_values

ROOT = pathlib.Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"

REQUIRED = [
    "DATABASE_URL",
    "GROQ_API_KEY",
    "TAVILY_API_KEY",
    "OPENWEATHER_API_KEY",
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "CRON_SECRET",
]
# Sent only if set in .env.
OPTIONAL = [
    "CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "ADMIN_EMAILS",
    "PUBLIC_URL", "TRIPS_PER_DAY", "CHANGES_PER_DAY", "DAILY_AI_CALLS",
    "PLANS_AT_ONCE",
]


def main():
    values = dotenv_values(ENV_FILE)
    if not (values.get("CRON_SECRET") or "").strip():
        with ENV_FILE.open("a", encoding="utf-8") as env:
            env.write(f"\n# Sent by Vercel to the daily clean-up\n"
                      f"CRON_SECRET={secrets.token_hex(32)}\n")
        values = dotenv_values(ENV_FILE)
        print("Made a new CRON_SECRET and added it to .env")

    missing = [name for name in REQUIRED if not (values.get(name) or "").strip()]
    if missing:
        sys.exit(f"Missing from .env: {', '.join(missing)}. Nothing was sent.")

    names = REQUIRED + [n for n in OPTIONAL if (values.get(n) or "").strip()]
    failed = []
    for name in names:
        result = subprocess.run(
            f"npx vercel env add {name} production --sensitive --force --yes",
            input=values[name].strip(), text=True, shell=True, cwd=ROOT,
            capture_output=True,
        )
        ok = result.returncode == 0
        print(f"{'ok    ' if ok else 'FAILED'} {name}")
        if not ok:
            failed.append(name)
            # Vercel's message, which doesn't contain the value.
            print("       " + (result.stderr or result.stdout).strip()[-300:])

    if failed:
        sys.exit(f"{len(failed)} not sent: {', '.join(failed)}")
    print(f"All {len(names)} settings are in Vercel (Production).")


if __name__ == "__main__":
    main()
