"""Print a JWT for calling the API. JWT_SECRET is read from the environment or the project's .env file.

Usage: python scripts/create_token.py <subject> <role> [<role> ...] [--hours N]
Example: python scripts/create_token.py alice writer
"""
import argparse
import os
import sys
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.auth import create_token  # noqa: E402

parser = argparse.ArgumentParser(description="Create an API token")
parser.add_argument("subject")
parser.add_argument("roles", nargs="+", choices=["reader", "writer"])
parser.add_argument("--hours", type=float, default=1)
args = parser.parse_args()

# Variables already set in the environment take precedence over .env.
load_dotenv(ROOT / ".env")
if not os.environ.get("JWT_SECRET"):
    sys.exit(f"JWT_SECRET is not set. Add it to {ROOT / '.env'} or export it.")

print(create_token(args.subject, args.roles, timedelta(hours=args.hours)))
