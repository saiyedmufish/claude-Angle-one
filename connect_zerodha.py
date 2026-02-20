"""
Authenticates with Zerodha Kite Connect and returns a session.

Usage:
    # As a module
    from connect_zerodha import get_kite_session
    kite = get_kite_session()

    # As a script (to generate your access token)
    python connect_zerodha.py
"""

import os
import sys
from kiteconnect import KiteConnect
import config

def get_kite_session() -> KiteConnect:
    """
    Authenticate with Zerodha Kite Connect using credentials from .env.
    Returns an authenticated KiteConnect object.
    """
    if not config.validate():
        sys.exit(1)

    kite = KiteConnect(api_key=config.ZERODHA_API_KEY)

    if not config.ZERODHA_ACCESS_TOKEN:
        print("Missing ZERODHA_ACCESS_TOKEN in .env file.")
        print("Run 'python connect_zerodha.py' to generate one.")
        sys.exit(1)

    kite.set_access_token(config.ZERODHA_ACCESS_TOKEN)

    try:
        # Test the connection by fetching profile
        kite.profile()
        print("Successfully connected to Zerodha!")
    except Exception as e:
        print(f"Connection failed: {e}")
        print("Your ACCESS_TOKEN might be expired. Access tokens expire daily.")
        print("Run 'python connect_zerodha.py' to generate a new one.")
        sys.exit(1)

    return kite

def generate_access_token():
    """Helper to generate a new access token via login URL."""
    if not config.ZERODHA_API_KEY or not config.ZERODHA_API_SECRET:
        print("Missing ZERODHA_API_KEY or ZERODHA_API_SECRET in .env")
        return

    kite = KiteConnect(api_key=config.ZERODHA_API_KEY)
    
    print("\n" + "="*50)
    print("ZERODHA ACCESS TOKEN GENERATION")
    print("="*50)
    
    login_url = kite.login_url()
    print(f"\n1. Open this URL in your browser:\n{login_url}")
    print("\n2. Log in and you will be redirected to a URL like:")
    print("   https://127.0.0.1/?request_token=YOUR_TOKEN&action=login&status=success")
    
    request_token = input("\n3. Paste the 'request_token' here: ").strip()
    
    if not request_token:
        print("Aborted.")
        return

    try:
        data = kite.generate_session(request_token, api_secret=config.ZERODHA_API_SECRET)
        access_token = data["access_token"]
        
        print("\n" + "="*50)
        print("SUCCESS! Your access token for today is:")
        print(access_token)
        print("="*50)
        print("\nAdd this line to your .env file:")
        print(f"ZERODHA_ACCESS_TOKEN={access_token}")
        print("\nNote: This token is valid until next morning's market open.")
        
    except Exception as e:
        print(f"\nFailed to generate session: {e}")

if __name__ == "__main__":
    if not config.ZERODHA_ACCESS_TOKEN:
        generate_access_token()
    else:
        try:
            get_kite_session()
            print("Current session is valid.")
        except:
            generate_access_token()
