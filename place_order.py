"""
Reference script for placing orders through AngelOne SmartAPI.

╔══════════════════════════════════════════════════════════════╗
║  WARNING: This script can place REAL orders with real money. ║
║  DRY_RUN is True by default — it only PRINTS what it would  ║
║  do. Do NOT set DRY_RUN = False unless you fully understand  ║
║  what you're doing and have tested thoroughly in small qty.  ║
╚══════════════════════════════════════════════════════════════╝

Usage (dry run — safe, no real orders):
    python place_order.py

To enable real orders, change DRY_RUN to False in the code.
Do this at your own risk.
"""

import sys
from connect_zerodha import get_kite_session

# ─────────────────────────────────────────────────────────
# SAFETY FLAG — When True, no real orders are placed.
# Only prints what it WOULD do.
DRY_RUN = True
# ─────────────────────────────────────────────────────────


def place_buy_order(
    kite,
    symbol: str = "RELIANCE",
    qty: int = 1,
    price: float = 0,
    order_type: str = "MARKET",
    dry_run: bool = True,
) -> str | None:
    """
    Place a buy order using Zerodha Kite.

    Args:
        kite: Authenticated KiteConnect session
        symbol: Trading symbol (e.g., "RELIANCE")
        qty: Number of shares
        price: Limit price (0 for market orders)
        order_type: "MARKET", "LIMIT", "SL", "SL-M"
        dry_run: If True, only prints details
    """
    print(f"\n📋 Order details (Kite):")
    print(f"   Action:     BUY")
    print(f"   Symbol:     {symbol}")
    print(f"   Quantity:   {qty}")
    print(f"   Type:       {order_type}")
    if order_type == "LIMIT":
        print(f"   Price:      ₹{price:,.2f}")
    print(f"   Product:    Cash & Carry (CNC)")

    if dry_run:
        print(f"\n   [DRY RUN] Order NOT placed. Set DRY_RUN=False to execute.")
        return None

    try:
        order_id = kite.place_order(
            variety=kite.VARIETY_REGULAR,
            exchange=kite.EXCHANGE_NSE,
            tradingsymbol=symbol,
            transaction_type=kite.TRANSACTION_TYPE_BUY,
            quantity=qty,
            product=kite.PRODUCT_CNC,
            order_type=getattr(kite, f"ORDER_TYPE_{order_type}"),
            price=price if order_type == "LIMIT" else 0,
        )
        print(f"\n   Order placed! Order ID: {order_id}")
        return order_id
    except Exception as e:
        print(f"\n   Order failed: {e}")
        return None


def place_sell_order(
    kite,
    symbol: str = "RELIANCE",
    qty: int = 1,
    price: float = 0,
    order_type: str = "MARKET",
    dry_run: bool = True,
) -> str | None:
    """
    Place a sell order.
    """
    print(f"\n📋 Order details (Kite):")
    print(f"   Action:     SELL")
    print(f"   Symbol:     {symbol}")
    print(f"   Quantity:   {qty}")
    print(f"   Type:       {order_type}")
    if order_type == "LIMIT":
        print(f"   Price:      ₹{price:,.2f}")

    if dry_run:
        print(f"\n   [DRY RUN] Order NOT placed.")
        return None

    try:
        order_id = kite.place_order(
            variety=kite.VARIETY_REGULAR,
            exchange=kite.EXCHANGE_NSE,
            tradingsymbol=symbol,
            transaction_type=kite.TRANSACTION_TYPE_SELL,
            quantity=qty,
            product=kite.PRODUCT_CNC,
            order_type=getattr(kite, f"ORDER_TYPE_{order_type}"),
            price=price if order_type == "LIMIT" else 0,
        )
        print(f"\n   Order placed! Order ID: {order_id}")
        return order_id
    except Exception as e:
        print(f"\n   Order failed: {e}")
        return None


def place_stoploss_order(
    kite,
    symbol: str = "RELIANCE",
    qty: int = 1,
    price: float = 0,
    trigger_price: float = 0,
    dry_run: bool = True,
) -> str | None:
    """
    Place a stop-loss limit order on Kite.
    """
    if trigger_price <= 0 or price <= 0:
        print("Stop-loss orders need both price and trigger_price > 0")
        return None

    print(f"\n📋 Stop-Loss Order (Kite):")
    print(f"   Symbol:         {symbol}")
    print(f"   Quantity:       {qty}")
    print(f"   Trigger Price:  ₹{trigger_price:,.2f}")
    print(f"   Limit Price:    ₹{price:,.2f}")

    if dry_run:
        print(f"\n   [DRY RUN] Order NOT placed.")
        return None

    try:
        order_id = kite.place_order(
            variety=kite.VARIETY_REGULAR,
            exchange=kite.EXCHANGE_NSE,
            tradingsymbol=symbol,
            transaction_type=kite.TRANSACTION_TYPE_SELL,
            quantity=qty,
            product=kite.PRODUCT_CNC,
            order_type=kite.ORDER_TYPE_SL,
            price=price,
            trigger_price=trigger_price,
        )
        print(f"\n   Stop-loss order placed! Order ID: {order_id}")
        return order_id
    except Exception as e:
        print(f"\n   Order failed: {e}")
        return None


def check_order_status(kite, order_id: str, dry_run: bool = True) -> list | None:
    """
    Check the status of an order by order ID.
    Kite returns the order history for that ID.
    """
    if dry_run:
        print(f"\n   [DRY RUN] Would check status of order: {order_id}")
        return None

    try:
        history = kite.order_history(order_id)
        if history:
            latest = history[-1]
            print(f"\n   Order {order_id}:")
            print(f"   Status:  {latest.get('status')}")
            print(f"   Symbol:  {latest.get('tradingsymbol')}")
            print(f"   Qty:     {latest.get('quantity')}")
            print(f"   Price:   {latest.get('price')}")
            return history
        
        print(f"   Order {order_id} not found.")
        return None
    except Exception as e:
        print(f"   Failed to fetch order status: {e}")
        return None


def cancel_order(kite, order_id: str, variety: str = "regular", dry_run: bool = True) -> bool:
    """
    Cancel an open order.
    """
    print(f"\n   Cancelling order: {order_id} (variety: {variety})")

    if dry_run:
        print(f"   [DRY RUN] Order NOT cancelled.")
        return False

    try:
        kite.cancel_order(variety, order_id)
        print(f"   Order cancel request sent.")
        return True
    except Exception as e:
        print(f"   Cancel failed: {e}")
        return False


def main():
    """
    Demo: walks through each operation in dry-run mode.
    """
    if DRY_RUN:
        print("=" * 55)
        print("  RUNNING IN DRY-RUN MODE — no real orders will be placed")
        print("=" * 55)
    else:
        print("!" * 55)
        print("  LIVE MODE — orders WILL be placed with real money!")
        print("  Press Ctrl+C within 5 seconds to abort...")
        print("!" * 55)
        import time
        time.sleep(5)

    kite = get_kite_session()

    # Example 1: Market buy order
    print("\n--- Example 1: Market Buy Order ---")
    order_id = place_buy_order(
        kite,
        symbol="RELIANCE",
        qty=1,
        order_type="MARKET",
        dry_run=DRY_RUN,
    )

    # Example 2: Limit sell order
    print("\n--- Example 2: Limit Sell Order ---")
    place_sell_order(
        kite,
        symbol="RELIANCE",
        qty=1,
        price=1350.00,
        order_type="LIMIT",
        dry_run=DRY_RUN,
    )

    # Example 3: Stop-loss order
    print("\n--- Example 3: Stop-Loss Order ---")
    place_stoploss_order(
        kite,
        symbol="RELIANCE",
        qty=1,
        price=1245.00,
        trigger_price=1250.00,
        dry_run=DRY_RUN,
    )

    # Example 4: Check order status
    print("\n--- Example 4: Check Order Status ---")
    if order_id:
        check_order_status(kite, order_id, dry_run=DRY_RUN)
    else:
        print("   No order ID to check (dry run)")

    # Example 5: Cancel an order
    print("\n--- Example 5: Cancel Order ---")
    if order_id:
        cancel_order(kite, order_id, dry_run=DRY_RUN)
    else:
        print("   No order ID to cancel (dry run)")

    print("\nDone. All examples ran in", "DRY RUN" if DRY_RUN else "LIVE", "mode.")


if __name__ == "__main__":
    main()
