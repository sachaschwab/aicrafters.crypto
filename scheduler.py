"""Scheduled tasks for updating crypto prices and market index prices."""

from datetime import datetime, timedelta
from apscheduler.schedulers.background import BackgroundScheduler
from database import (
    get_tracked_symbols, insert_prices, update_symbol_fetched,
    get_tracked_indexes, update_index_fetched,
    insert_daily_prices, get_daily_max_date,
    insert_five_min_prices, get_five_min_max_date,
)
from api import FMPClient


def update_all_prices():
    """
    Fetch and update prices for all active tracked symbols.
    This function is called by the scheduler.
    """
    print(f"[SCHEDULER] Starting price update at {datetime.now()}")
    
    try:
        # Get all tracked symbols
        symbols = get_tracked_symbols()
        active_symbols = [sym for sym in symbols if sym["is_active"]]
        
        if not active_symbols:
            print("[SCHEDULER] No active symbols to update")
            return
        
        print(f"[SCHEDULER] Updating {len(active_symbols)} symbols: {[s['symbol'] for s in active_symbols]}")
        
        # Initialize API client
        client = FMPClient()
        
        success_count = 0
        error_count = 0
        
        # Fetch prices for each symbol
        for sym in active_symbols:
            symbol = sym["symbol"]
            try:
                print(f"[SCHEDULER] Fetching prices for {symbol}...")
                prices = client.get_hourly_prices(symbol)
                
                if prices:
                    inserted = insert_prices(symbol, prices)
                    update_symbol_fetched(symbol)
                    print(f"[SCHEDULER] ✓ {symbol}: Fetched {len(prices)} records, inserted/updated {inserted}")
                    success_count += 1
                else:
                    print(f"[SCHEDULER] ✗ {symbol}: No prices returned from API")
                    error_count += 1
                    
            except Exception as e:
                print(f"[SCHEDULER] ✗ {symbol}: Error - {str(e)}")
                error_count += 1
        
        print(f"[SCHEDULER] Update complete: {success_count} successful, {error_count} errors")
        
    except Exception as e:
        print(f"[SCHEDULER] Fatal error during price update: {str(e)}")
        import traceback
        traceback.print_exc()


def _filter_five_min_deltas(prices, latest_ts):
    """
    Keep only candles newer than latest_ts - 15 minutes.
    Small overlap absorbs provider corrections around the latest bar.
    """
    if latest_ts is None:
        return prices
    cutoff = latest_ts - timedelta(minutes=15)
    filtered = []
    for row in prices:
        raw = row.get("date")
        if not raw:
            continue
        try:
            ts = datetime.strptime(raw, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        if ts >= cutoff:
            filtered.append(row)
    return filtered


def update_all_five_min_prices():
    """
    Update native 5-minute prices for all active symbols and indexes.
    On first run for a symbol, all available rows are stored.
    On subsequent runs, only recent deltas are upserted.
    """
    print(f"[SCHEDULER] Starting 5-minute price update at {datetime.now()}")
    try:
        client = FMPClient()

        crypto_symbols = [s["symbol"] for s in get_tracked_symbols() if s["is_active"]]
        index_symbols = [i["symbol"] for i in get_tracked_indexes()]
        symbols = sorted(set(crypto_symbols + index_symbols))

        if not symbols:
            print("[SCHEDULER] No symbols/indexes to update for 5-minute data")
            return

        print(f"[SCHEDULER] Updating 5-minute data for {len(symbols)} symbols")

        for symbol in symbols:
            try:
                full_rows = client.get_5min_prices(symbol, keep_only_full_hours=False)
                if not full_rows:
                    print(f"[SCHEDULER] ✗ {symbol}: No 5-minute rows returned")
                    continue

                latest = get_five_min_max_date(symbol)
                delta_rows = _filter_five_min_deltas(full_rows, latest)
                inserted = insert_five_min_prices(symbol, delta_rows)

                if symbol in crypto_symbols:
                    update_symbol_fetched(symbol)
                if symbol in index_symbols:
                    update_index_fetched(symbol)

                mode = "FULL" if latest is None else "DELTA"
                print(
                    f"[SCHEDULER] ✓ {symbol}: {mode} source={len(full_rows)} "
                    f"delta={len(delta_rows)} upserted={inserted}"
                )
            except Exception as e:
                print(f"[SCHEDULER] ✗ {symbol}: 5-minute update error - {e}")
    except Exception as e:
        print(f"[SCHEDULER] Fatal error during 5-minute update: {e}")
        import traceback
        traceback.print_exc()


def update_all_index_prices():
    """
    Fetch and update prices for all active tracked market indexes.
    Prices are stored in the same hourly_prices table as crypto data.
    """
    print(f"[SCHEDULER] Starting index price update at {datetime.now()}")
    try:
        indexes = get_tracked_indexes()
        if not indexes:
            print("[SCHEDULER] No active indexes to update")
            return

        print(f"[SCHEDULER] Updating {len(indexes)} indexes: {[i['symbol'] for i in indexes]}")
        client = FMPClient()

        for idx in indexes:
            symbol = idx["symbol"]
            try:
                print(f"[SCHEDULER] Fetching 5-min prices for {symbol} (filtering to :00 candles)...")
                prices = client.get_5min_prices(symbol, keep_only_full_hours=True)
                if prices:
                    inserted = insert_prices(symbol, prices)
                    update_index_fetched(symbol)
                    print(f"[SCHEDULER] ✓ {symbol}: Stored {inserted} full-hour records")
                else:
                    print(f"[SCHEDULER] ✗ {symbol}: No prices returned from API")
            except Exception as e:
                print(f"[SCHEDULER] ✗ {symbol}: Error - {str(e)}")

    except Exception as e:
        print(f"[SCHEDULER] Fatal error during index update: {str(e)}")
        import traceback
        traceback.print_exc()


def backfill_daily_eod_prices(years_back: int = 5):
    """Backfill daily EOD prices (last N years) for all active symbols."""
    print(f"[SCHEDULER] Starting daily EOD backfill ({years_back}y) at {datetime.now()}")
    try:
        symbols = get_tracked_symbols()
        active_symbols = [sym for sym in symbols if sym["is_active"]]
        if not active_symbols:
            print("[SCHEDULER] No active symbols for daily backfill")
            return

        client = FMPClient()
        for sym in active_symbols:
            symbol = sym["symbol"]
            try:
                eod_rows = client.get_daily_eod_full(symbol, years_back=years_back)
                if not eod_rows:
                    print(f"[SCHEDULER] ✗ {symbol}: No EOD rows returned")
                    continue
                inserted = insert_daily_prices(symbol, eod_rows)
                print(f"[SCHEDULER] ✓ {symbol}: Upserted {inserted} daily rows")
            except Exception as e:
                print(f"[SCHEDULER] ✗ {symbol}: Daily backfill error - {e}")
    except Exception as e:
        print(f"[SCHEDULER] Fatal error during daily backfill: {e}")


def update_daily_eod_deltas(years_back: int = 5):
    """
    Refresh daily EOD data for all active symbols.
    Pulls EOD full history but only upserts rows newer than local max date
    (with a small overlap buffer of 2 days for corrections).
    """
    print(f"[SCHEDULER] Starting daily EOD delta refresh at {datetime.now()}")
    try:
        symbols = get_tracked_symbols()
        active_symbols = [sym for sym in symbols if sym["is_active"]]
        if not active_symbols:
            print("[SCHEDULER] No active symbols for daily delta refresh")
            return

        client = FMPClient()
        for sym in active_symbols:
            symbol = sym["symbol"]
            try:
                eod_rows = client.get_daily_eod_full(symbol, years_back=years_back)
                if not eod_rows:
                    print(f"[SCHEDULER] ✗ {symbol}: No EOD rows returned")
                    continue

                max_date = get_daily_max_date(symbol)
                if max_date is None:
                    delta_rows = eod_rows
                else:
                    from datetime import timedelta
                    cutoff = max_date - timedelta(days=2)
                    delta_rows = []
                    for row in eod_rows:
                        raw = (row.get("date") or "")[:10]
                        if not raw:
                            continue
                        try:
                            d = datetime.strptime(raw, "%Y-%m-%d").date()
                        except ValueError:
                            continue
                        if d >= cutoff:
                            delta_rows.append(row)

                if not delta_rows:
                    print(f"[SCHEDULER] • {symbol}: Daily data already up to date")
                    continue

                inserted = insert_daily_prices(symbol, delta_rows)
                print(f"[SCHEDULER] ✓ {symbol}: Daily delta upserted {inserted} rows")
            except Exception as e:
                print(f"[SCHEDULER] ✗ {symbol}: Daily delta error - {e}")
    except Exception as e:
        print(f"[SCHEDULER] Fatal error during daily delta refresh: {e}")


def start_scheduler():
    """
    Initialize and start the background scheduler.
    Updates prices every hour.
    """
    scheduler = BackgroundScheduler()
    
    # Schedule the update_all_prices function to run every hour
    scheduler.add_job(
        func=update_all_prices,
        trigger="interval",
        hours=1,
        id="update_prices",
        name="Update crypto prices",
        replace_existing=True,
        # Run immediately on startup as well
        next_run_time=datetime.now()
    )
    
    scheduler.add_job(
        func=update_all_index_prices,
        trigger="interval",
        hours=1,
        id="update_index_prices",
        name="Update market index prices",
        replace_existing=True,
        next_run_time=datetime.now()
    )

    # Daily EOD delta refresh (separate long-range daily dataset).
    scheduler.add_job(
        func=update_all_five_min_prices,
        trigger="interval",
        minutes=5,
        id="update_five_min_prices",
        name="Update native 5-minute prices",
        replace_existing=True,
        next_run_time=datetime.now()
    )

    scheduler.add_job(
        func=update_daily_eod_deltas,
        trigger="interval",
        hours=24,
        id="update_daily_eod_deltas",
        name="Update daily EOD deltas",
        replace_existing=True,
        next_run_time=datetime.now()
    )

    scheduler.start()
    print("[SCHEDULER] Background scheduler started - hourly crypto/index, 5-minute, and daily EOD delta jobs are active")

    return scheduler
