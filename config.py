"""
Loads credentials from .env file.

All SmartAPI and Anthropic credentials are read from environment variables
so nothing sensitive ends up in source control.
"""

import os
import sys
from dotenv import load_dotenv

load_dotenv()

ZERODHA_API_KEY = os.getenv("ZERODHA_API_KEY")
ZERODHA_API_SECRET = os.getenv("ZERODHA_API_SECRET")
ZERODHA_ACCESS_TOKEN = os.getenv("ZERODHA_ACCESS_TOKEN")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")


def validate() -> bool:
    """Check that all required credentials are present. Prints what's missing."""
    missing = []
    if not ZERODHA_API_KEY:
        missing.append("ZERODHA_API_KEY")
    if not ZERODHA_API_SECRET:
        missing.append("ZERODHA_API_SECRET")
    # Note: ZERODHA_ACCESS_TOKEN might be missing initially and generated later
    if not ANTHROPIC_API_KEY:
        missing.append("ANTHROPIC_API_KEY")

    if missing:
        print("Missing credentials in .env file:")
        for var in missing:
            print(f"  - {var}")
        print("\nMake sure your .env file has the required Zerodha and Anthropic keys.")
        return False
    return True


if __name__ == "__main__":
    if validate():
        print("All credentials loaded successfully.")
    else:
        sys.exit(1)
