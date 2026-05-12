"""
Main script to fetch and store hourly crypto prices.

Usage:
    python main.py              # Fetch BTC/USD prices and store in database
    python main.py --setup      # Setup database only
    python main.py --symbol ETH # Fetch different symbol (e.g., ETHUSD)
"""

import argparse
from database import setup_database, insert_prices, get_latest_price, get_price_count
from api import FMPClient


def main():
    parser = argparse.ArgumentParser(
        description="Fetch and store hourly crypto prices from Financial Modeling Prep API"
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Setup the database (create database and tables)"
    )
    parser.add_argument(
        "--symbol",
        type=str,
        default="BTCUSD",
        help="Crypto symbol to fetch (default: BTCUSD)"
    )
    
    args = parser.parse_args()
    
    if args.setup:
        setup_database()
        return
    
    # Ensure database is set up
    print("Ensuring database is ready...")
    setup_database()
    
    # Fetch prices from API
    symbol = args.symbol.upper()
    print(f"\nFetching hourly prices for {symbol}...")
    
    client = FMPClient()
    prices = client.get_hourly_prices(symbol)
    
    if not prices:
        print("No prices fetched. Check API connection and symbol.")
        return
    
    # Store prices in database
    print(f"\nStoring {len(prices)} price records...")
    inserted = insert_prices(symbol, prices)
    print(f"Inserted/updated {inserted} records.")
    
    # Show summary
    total = get_price_count(symbol)
    latest = get_latest_price(symbol)
    
    print(f"\n{'='*50}")
    print(f"Summary for {symbol}")
    print(f"{'='*50}")
    print(f"Total records in database: {total}")
    
    if latest:
        print(f"\nLatest price:")
        print(f"  Date:   {latest['date']}")
        print(f"  Open:   ${latest['open']:,.2f}")
        print(f"  High:   ${latest['high']:,.2f}")
        print(f"  Low:    ${latest['low']:,.2f}")
        print(f"  Close:  ${latest['close']:,.2f}")
        if latest['volume']:
            print(f"  Volume: {latest['volume']:,.2f}")


if __name__ == "__main__":
    main()

