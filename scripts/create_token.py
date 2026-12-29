"""Print a JWT for calling the API. Requires JWT_SECRET in the environment.

Usage: python scripts/create_token.py <subject> <role> [<role> ...] [--hours N]
Example: python scripts/create_token.py alice writer
"""
import argparse
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.auth import create_token  # noqa: E402

parser = argparse.ArgumentParser(description="Create an API token")
parser.add_argument("subject")
parser.add_argument("roles", nargs="+", choices=["reader", "writer"])
parser.add_argument("--hours", type=float, default=1)
args = parser.parse_args()

print(create_token(args.subject, args.roles, timedelta(hours=args.hours)))
