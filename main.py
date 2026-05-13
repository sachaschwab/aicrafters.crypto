"""
Main script to fetch and store hourly crypto prices.

Usage:
    python main.py              # Fetch BTC/USD prices and store in database
    python main.py --setup      # Setup database only
    python main.py --symbol ETH # Fetch different symbol (e.g., ETHUSD)
"""

import argparse
from datetime import datetime, timedelta
from database import (
    setup_database, insert_prices, get_latest_price, get_price_count,
    get_tracked_symbols, insert_daily_prices, get_daily_max_date,
)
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
    parser.add_argument(
        "--backfill-daily",
        action="store_true",
        help="Backfill daily EOD data for tracked symbols (or the given --symbol)"
    )
    parser.add_argument(
        "--refresh-daily-delta",
        action="store_true",
        help="Refresh daily EOD delta rows for tracked symbols (or the given --symbol)"
    )
    parser.add_argument(
        "--years",
        type=int,
        default=5,
        help="Years of daily EOD history to keep/backfill (default: 5)"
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
    client = FMPClient()

    if args.backfill_daily:
        targets = [symbol] if args.symbol else []
        if args.symbol == "BTCUSD":
            # default --symbol means run for all tracked symbols
            targets = [s["symbol"] for s in get_tracked_symbols() if s["is_active"]]
        print(f"\nBackfilling daily EOD prices ({args.years}y) for {len(targets)} symbols...")
        for sym in targets:
            rows = client.get_daily_eod_full(sym, years_back=args.years)
            inserted = insert_daily_prices(sym, rows)
            print(f"  {sym}: fetched {len(rows)}, upserted {inserted}")
        return

    if args.refresh_daily_delta:
        targets = [symbol] if args.symbol else []
        if args.symbol == "BTCUSD":
            targets = [s["symbol"] for s in get_tracked_symbols() if s["is_active"]]
        print(f"\nRefreshing daily EOD deltas ({args.years}y source) for {len(targets)} symbols...")
        for sym in targets:
            rows = client.get_daily_eod_full(sym, years_back=args.years)
            max_date = get_daily_max_date(sym)
            if max_date is None:
                delta_rows = rows
            else:
                cutoff = max_date - timedelta(days=2)
                delta_rows = []
                for row in rows:
                    raw = (row.get("date") or "")[:10]
                    if not raw:
                        continue
                    d = datetime.strptime(raw, "%Y-%m-%d").date()
                    if d >= cutoff:
                        delta_rows.append(row)
            inserted = insert_daily_prices(sym, delta_rows)
            print(f"  {sym}: source {len(rows)}, delta {len(delta_rows)}, upserted {inserted}")
        return

    print(f"\nFetching hourly prices for {symbol}...")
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
