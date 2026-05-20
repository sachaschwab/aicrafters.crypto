"""Flask web application for displaying crypto price timeline."""

import os
from flask import Flask, render_template, jsonify, request, session, redirect, url_for
from functools import wraps
import psycopg2
from config import Config
from datetime import datetime, timedelta
from database import (
    get_tracked_symbols, add_symbol, remove_symbol,
    update_symbol_fetched, insert_prices, seed_default_symbols,
    setup_database, get_volatility_metrics, CURATED_SYMBOLS,
    get_tracked_indexes, seed_default_indexes, update_index_fetched,
)
from api import FMPClient
from scheduler import start_scheduler

app = Flask(__name__)
app.secret_key = Config.SECRET_KEY

# Ensure database is set up on startup
try:
    print("[STARTUP] Ensuring database tables exist...")
    setup_database()
    seed_default_symbols()
    seed_default_indexes()
    tracked = get_tracked_symbols()
    tracked_set = {s["symbol"] for s in tracked}
    curated_set = {s for s, _ in CURATED_SYMBOLS}
    missing = sorted(list(curated_set - tracked_set))
    print(
        f"[STARTUP] Curated symbol sync: {len(tracked_set & curated_set)}/{len(curated_set)} present"
        + (f"; missing: {missing}" if missing else "")
    )
    print("[STARTUP] Database setup complete!")
except Exception as e:
    print(f"[STARTUP WARNING] Database setup had issues: {e}")

# Start the background scheduler for automatic price updates.
# In Flask debug mode the Werkzeug reloader forks the process; the scheduler
# must only start in the actual child worker (WERKZEUG_RUN_MAIN='true'), not
# in the reloader parent — otherwise two schedulers run simultaneously and
# every job fires twice.  In production (debug=False) the check is always True.
_in_reloader_child = os.environ.get("WERKZEUG_RUN_MAIN") == "true"
_debug_mode = os.environ.get("FLASK_ENV") != "production"

if not _debug_mode or _in_reloader_child:
    try:
        scheduler = start_scheduler()
        print("[STARTUP] Price update scheduler initialized successfully!")
    except Exception as e:
        print(f"[STARTUP WARNING] Failed to start scheduler: {e}")


def get_db_connection():
    """Get a database connection."""
    return psycopg2.connect(**Config.get_db_params())


VALID_INTERVALS = ("5m", "15m", "30m", "1h", "4h", "1d")


def _normalize_interval(raw: str) -> str:
    interval = (raw or "1h").strip().lower()
    return interval if interval in VALID_INTERVALS else "1h"


def _aggregate_rows(rows, minutes: int):
    """Aggregate ordered OHLCV rows into fixed minute buckets."""
    if not rows:
        return []

    bucket_seconds = minutes * 60
    buckets = {}

    for date, open_, high, low, close, volume in rows:
        bucket_start = datetime.fromtimestamp(
            int(date.timestamp()) // bucket_seconds * bucket_seconds
        )
        bucket = buckets.get(bucket_start)
        if bucket is None:
            buckets[bucket_start] = {
                "date": bucket_start,
                "open": open_,
                "high": high,
                "low": low,
                "close": close,
                "volume": volume or 0,
                "last_date": date,
            }
            continue

        bucket["high"] = max(bucket["high"], high)
        bucket["low"] = min(bucket["low"], low)
        bucket["volume"] += volume or 0
        if date >= bucket["last_date"]:
            bucket["close"] = close
            bucket["last_date"] = date

    return [
        (
            bucket["date"],
            bucket["open"],
            bucket["high"],
            bucket["low"],
            bucket["close"],
            bucket["volume"],
        )
        for _, bucket in sorted(buckets.items())
    ]


def _fetch_prices_for_interval(cur, symbol: str, interval: str):
    """Fetch series rows for requested interval from the appropriate table."""
    if interval in ("5m", "15m", "30m"):
        cur.execute("""
            SELECT date, open, high, low, close, volume
            FROM five_min_prices
            WHERE symbol = %s
            ORDER BY date ASC
        """, (symbol,))
        rows = cur.fetchall()
        if interval == "5m":
            return rows
        return _aggregate_rows(rows, 15 if interval == "15m" else 30)
    elif interval == "1h":
        cur.execute("""
            SELECT date, open, high, low, close, volume
            FROM hourly_prices
            WHERE symbol = %s
            ORDER BY date ASC
        """, (symbol,))
    elif interval == "4h":
        cur.execute("""
            SELECT date, open, high, low, close, volume
            FROM hourly_prices
            WHERE symbol = %s
              AND EXTRACT(HOUR FROM date)::int % 4 = 0
            ORDER BY date ASC
        """, (symbol,))
    else:  # 1d from hourly table
        cur.execute("""
            SELECT date, open, high, low, close, volume
            FROM hourly_prices
            WHERE symbol = %s
              AND EXTRACT(HOUR FROM date)::int = 0
            ORDER BY date ASC
        """, (symbol,))
    return cur.fetchall()


def admin_required(f):
    """Decorator to require admin authentication."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_authenticated'):
            return jsonify({"error": "Admin authentication required"}), 401
        return f(*args, **kwargs)
    return decorated_function


@app.route("/")
def index():
    """Render the main page."""
    return render_template("index.html")


@app.route("/admin")
def admin():
    """Render the admin page."""
    return render_template("admin.html")


@app.route("/admin/login", methods=["POST"])
def admin_login():
    """Handle admin login."""
    data = request.get_json()
    password = data.get("password", "")
    
    if password == Config.ADMIN_PASSWORD:
        session['admin_authenticated'] = True
        return jsonify({"success": True})
    
    return jsonify({"error": "Invalid password"}), 401


@app.route("/admin/logout", methods=["POST"])
def admin_logout():
    """Handle admin logout."""
    session.pop('admin_authenticated', None)
    return jsonify({"success": True})


@app.route("/api/prices")
@app.route("/api/prices/<symbol>")
def get_prices(symbol="BTCUSD"):
    """Get price data for the chart."""
    symbol = symbol.upper()
    interval = _normalize_interval(request.args.get("interval", "1h"))
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            rows = _fetch_prices_for_interval(cur, symbol, interval)
            
            prices = [{
                "date": row[0].isoformat(),
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5]) if row[5] else 0,
            } for row in rows]
            
            return jsonify(prices)
    finally:
        conn.close()


@app.route("/api/stats")
@app.route("/api/stats/<symbol>")
def get_stats(symbol="BTCUSD"):
    """Get summary statistics."""
    symbol = symbol.upper()
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    COUNT(*) as total_records,
                    MIN(date) as oldest,
                    MAX(date) as newest,
                    (SELECT close FROM hourly_prices WHERE symbol = %s ORDER BY date DESC LIMIT 1) as current_price,
                    (SELECT close FROM hourly_prices WHERE symbol = %s ORDER BY date ASC LIMIT 1) as first_price,
                    MIN(low) as all_time_low,
                    MAX(high) as all_time_high
                FROM hourly_prices
                WHERE symbol = %s
            """, (symbol, symbol, symbol))
            row = cur.fetchone()
            
            current = float(row[3]) if row[3] else 0
            first = float(row[4]) if row[4] else 0
            change_pct = ((current - first) / first * 100) if first else 0
            
            return jsonify({
                "symbol": symbol,
                "total_records": row[0],
                "oldest": row[1].isoformat() if row[1] else None,
                "newest": row[2].isoformat() if row[2] else None,
                "current_price": current,
                "first_price": first,
                "change_pct": round(change_pct, 2),
                "all_time_low": float(row[5]) if row[5] else 0,
                "all_time_high": float(row[6]) if row[6] else 0,
            })
    finally:
        conn.close()


# Symbol management endpoints (admin only)

@app.route("/api/symbols")
def list_symbols():
    """Get all tracked symbols."""
    symbols = get_tracked_symbols()
    return jsonify(symbols)


@app.route("/api/symbols", methods=["POST"])
@admin_required
def create_symbol():
    """Add a new symbol to track."""
    try:
        data = request.get_json()
        symbol = data.get("symbol", "").strip().upper()
        name = data.get("name", "").strip() or None
        
        if not symbol:
            return jsonify({"error": "Symbol is required"}), 400
        
        if not symbol.endswith("USD"):
            symbol = symbol + "USD"
        
        result = add_symbol(symbol, name)
        return jsonify(result), 201
    except Exception as e:
        print(f"[ERROR] Failed to add symbol: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@app.route("/api/symbols/<symbol>", methods=["DELETE"])
@admin_required
def delete_symbol(symbol):
    """Remove a symbol from tracking."""
    deleted = remove_symbol(symbol.upper())
    if deleted:
        return jsonify({"success": True})
    return jsonify({"error": "Symbol not found"}), 404


@app.route("/api/symbols/fetch/<symbol>", methods=["POST"])
@admin_required
def fetch_symbol_prices(symbol):
    """Fetch prices for a specific symbol."""
    symbol = symbol.upper()
    
    client = FMPClient()
    prices = client.get_hourly_prices(symbol)
    
    if not prices:
        return jsonify({
            "success": False,
            "error": "Failed to fetch prices from API"
        }), 500
    
    inserted = insert_prices(symbol, prices)
    update_symbol_fetched(symbol)
    
    return jsonify({
        "success": True,
        "symbol": symbol,
        "fetched": len(prices),
        "inserted": inserted
    })


@app.route("/api/symbols/fetch-all", methods=["POST"])
@admin_required
def fetch_all_prices():
    """Fetch prices for all tracked symbols (manual trigger)."""
    from scheduler import update_all_prices
    
    # Use the scheduler's update function
    # This will run in the request thread, but that's okay for manual triggers
    try:
        update_all_prices()
        return jsonify({
            "success": True,
            "message": "Price update initiated successfully"
        })
    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/indexes")
def list_indexes():
    """Get all tracked market indexes."""
    indexes = get_tracked_indexes()
    return jsonify(indexes)


@app.route("/api/indexes/<path:symbol>/prices")
def get_index_prices(symbol):
    """
    Get hourly price data for a market index (e.g. ^GSPC).
    Uses <path:> converter so the ^ character in the symbol is handled correctly.
    Prices are stored in the shared hourly_prices table.
    """
    conn = get_db_connection()
    try:
        with conn.cursor() as cur:
            days = request.args.get("days", 0, type=int)
            interval = _normalize_interval(request.args.get("interval", "1h"))
            rows = _fetch_prices_for_interval(cur, symbol, interval)

            if days > 0:
                cutoff = datetime.now() - timedelta(days=days)
                rows = [r for r in rows if r[0] >= cutoff]
            prices = [{
                "date": row[0].isoformat(),
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5]) if row[5] else 0,
            } for row in rows]
            return jsonify(prices)
    finally:
        conn.close()


@app.route("/api/volatility/<symbol>")
def get_volatility(symbol):
    """Get volatility metrics for a symbol across different time windows."""
    symbol = symbol.upper()
    try:
        metrics = get_volatility_metrics(symbol)
        return jsonify({
            "symbol": symbol,
            "metrics": metrics
        })
    except Exception as e:
        print(f"[ERROR] Failed to calculate volatility for {symbol}: {e}")
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    # Ensure database is set up and seeded
    setup_database()
    seed_default_symbols()
    
    # Use environment variable for port (Render sets PORT)
    port = int(os.getenv("PORT", 5050))
    debug = os.getenv("FLASK_ENV") != "production"
    
    app.run(debug=debug, host="0.0.0.0", port=port)
