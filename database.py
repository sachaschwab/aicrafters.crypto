"""Database setup and operations for crypto prices."""

import psycopg2
from psycopg2 import sql
from psycopg2.extras import execute_values
from datetime import datetime
from typing import List, Dict, Any, Optional

from config import Config

# Curated production symbol universe (synced at build/startup).
CURATED_SYMBOLS = [
    ("BTCUSD", "Bitcoin"),
    ("ETHUSD", "Ethereum"),
    ("ADAUSD", "Cardano"),
    ("SOLUSD", "Solana"),
    ("USDTUSD", "Tether"),
    ("XRPUSD", "XRP"),
    ("BNBUSD", "BNB"),
    ("USDCUSD", "USDC"),
    ("TRXUSD", "TRON"),
    ("DOGEUSD", "Dogecoin"),
    ("WBTUSD", "WhiteBIT Coin"),
    ("HYPEUSD", "Hyperliquid"),
    ("TONUSD", "Toncoin"),
    ("XLMUSD", "Stellar"),
    ("SUIUSD", "Sui"),
    ("LTCUSD", "Litecoin"),
    ("DAIUSD", "Dai"),
    ("MUSD", "MemeCore"),
    ("AVAXUSD", "Avalanche"),
    ("HBARUSD", "Hedera"),
    ("SHIBUSD", "Shiba Inu"),
    ("RAINUSD", "Rain"),
    ("CROUSD", "Cronos"),
    ("TAOUSD", "Bittensor"),
    ("XAUTUSD", "Tether Gold"),
    ("UNIUSD", "Uniswap"),
    ("BCHUSD", "Bitcoin Cash"),
    ("LINKUSD", "Chainlink"),
    ("XMRUSD", "Monero"),
    ("LEOUSD", "LEO Token"),
    ("ZECUSD", "Zcash"),
]


def create_database():
    """Create the crypto_prices database if it doesn't exist."""
    # Skip database creation if using DATABASE_URL (e.g., on Render)
    # The database is already created by the hosting provider
    if Config.DATABASE_URL:
        print(f"Using existing database from DATABASE_URL")
        return
    
    # Connect to default postgres database to create our database
    conn = psycopg2.connect(
        host=Config.DB_HOST,
        port=Config.DB_PORT,
        dbname="postgres",
        user=Config.DB_USER,
        password=Config.DB_PASSWORD,
    )
    conn.autocommit = True
    
    try:
        with conn.cursor() as cur:
            # Check if database exists
            cur.execute(
                "SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s",
                (Config.DB_NAME,)
            )
            exists = cur.fetchone()
            
            if not exists:
                cur.execute(sql.SQL("CREATE DATABASE {}").format(
                    sql.Identifier(Config.DB_NAME)
                ))
                print(f"Database '{Config.DB_NAME}' created successfully.")
            else:
                print(f"Database '{Config.DB_NAME}' already exists.")
    finally:
        conn.close()


def create_tables():
    """Create the necessary tables for storing crypto prices."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            # Create the hourly_prices table
            cur.execute("""
                CREATE TABLE IF NOT EXISTS hourly_prices (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL,
                    date TIMESTAMP NOT NULL,
                    open DECIMAL(20, 8) NOT NULL,
                    high DECIMAL(20, 8) NOT NULL,
                    low DECIMAL(20, 8) NOT NULL,
                    close DECIMAL(20, 8) NOT NULL,
                    volume DECIMAL(30, 8),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, date)
                );
                
                CREATE INDEX IF NOT EXISTS idx_hourly_prices_symbol 
                    ON hourly_prices(symbol);
                CREATE INDEX IF NOT EXISTS idx_hourly_prices_date 
                    ON hourly_prices(date);
                CREATE INDEX IF NOT EXISTS idx_hourly_prices_symbol_date 
                    ON hourly_prices(symbol, date);

                -- Native 5-minute prices (crypto + indexes)
                CREATE TABLE IF NOT EXISTS five_min_prices (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL,
                    date TIMESTAMP NOT NULL,
                    open DECIMAL(20, 8) NOT NULL,
                    high DECIMAL(20, 8) NOT NULL,
                    low DECIMAL(20, 8) NOT NULL,
                    close DECIMAL(20, 8) NOT NULL,
                    volume DECIMAL(30, 8),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, date)
                );
                CREATE INDEX IF NOT EXISTS idx_five_min_prices_symbol
                    ON five_min_prices(symbol);
                CREATE INDEX IF NOT EXISTS idx_five_min_prices_date
                    ON five_min_prices(date);
                CREATE INDEX IF NOT EXISTS idx_five_min_prices_symbol_date
                    ON five_min_prices(symbol, date);

                -- Daily EOD prices (separate from hourly)
                CREATE TABLE IF NOT EXISTS daily_prices (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL,
                    date DATE NOT NULL,
                    open DECIMAL(20, 8) NOT NULL,
                    high DECIMAL(20, 8) NOT NULL,
                    low DECIMAL(20, 8) NOT NULL,
                    close DECIMAL(20, 8) NOT NULL,
                    volume DECIMAL(30, 8),
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(symbol, date)
                );
                CREATE INDEX IF NOT EXISTS idx_daily_prices_symbol
                    ON daily_prices(symbol);
                CREATE INDEX IF NOT EXISTS idx_daily_prices_date
                    ON daily_prices(date);
                CREATE INDEX IF NOT EXISTS idx_daily_prices_symbol_date
                    ON daily_prices(symbol, date);
                    
                -- Tracked symbols table
                CREATE TABLE IF NOT EXISTS tracked_symbols (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL UNIQUE,
                    name VARCHAR(100),
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_fetched_at TIMESTAMP
                );

                -- Tracked stock/market indexes table
                -- Prices are stored in the shared hourly_prices table
                CREATE TABLE IF NOT EXISTS tracked_indexes (
                    id SERIAL PRIMARY KEY,
                    symbol VARCHAR(20) NOT NULL UNIQUE,
                    name VARCHAR(100),
                    is_active BOOLEAN DEFAULT TRUE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_fetched_at TIMESTAMP
                );
            """)
            conn.commit()
            print("Tables and indexes created successfully.")
    finally:
        conn.close()


def insert_prices(symbol: str, prices: List[Dict[str, Any]]) -> int:
    """
    Insert price data into the database.
    
    Args:
        symbol: The crypto symbol (e.g., 'BTCUSD')
        prices: List of price dictionaries from the API
        
    Returns:
        Number of rows inserted
    """
    if not prices:
        return 0
    
    conn = psycopg2.connect(**Config.get_db_params())
    inserted = 0
    
    try:
        with conn.cursor() as cur:
            # Prepare data for bulk insert
            values = []
            for price in prices:
                date = datetime.strptime(price["date"], "%Y-%m-%d %H:%M:%S")
                values.append((
                    symbol,
                    date,
                    price["open"],
                    price["high"],
                    price["low"],
                    price["close"],
                    price.get("volume"),
                ))
            
            # Use ON CONFLICT to handle duplicates
            query = """
                INSERT INTO hourly_prices (symbol, date, open, high, low, close, volume)
                VALUES %s
                ON CONFLICT (symbol, date) DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume
            """
            
            execute_values(cur, query, values)
            inserted = cur.rowcount
            conn.commit()
            
    finally:
        conn.close()
    
    return inserted


def insert_daily_prices(symbol: str, prices: List[Dict[str, Any]]) -> int:
    """
    Insert daily EOD price data into daily_prices.
    Accepts rows where date is either YYYY-MM-DD or YYYY-MM-DD HH:MM:SS.
    """
    if not prices:
        return 0

    conn = psycopg2.connect(**Config.get_db_params())
    inserted = 0

    try:
        with conn.cursor() as cur:
            values = []
            for price in prices:
                raw_date = (price.get("date") or "")[:10]
                if not raw_date:
                    continue
                d = datetime.strptime(raw_date, "%Y-%m-%d").date()
                values.append((
                    symbol,
                    d,
                    price["open"],
                    price["high"],
                    price["low"],
                    price["close"],
                    price.get("volume"),
                ))

            if not values:
                return 0

            query = """
                INSERT INTO daily_prices (symbol, date, open, high, low, close, volume)
                VALUES %s
                ON CONFLICT (symbol, date) DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume
            """
            execute_values(cur, query, values)
            inserted = cur.rowcount
            conn.commit()
    finally:
        conn.close()

    return inserted


def insert_five_min_prices(symbol: str, prices: List[Dict[str, Any]]) -> int:
    """
    Insert 5-minute data into five_min_prices.
    Accepts API rows with datetime string "YYYY-MM-DD HH:MM:SS".
    """
    if not prices:
        return 0

    conn = psycopg2.connect(**Config.get_db_params())
    inserted = 0
    try:
        with conn.cursor() as cur:
            values = []
            for price in prices:
                date = datetime.strptime(price["date"], "%Y-%m-%d %H:%M:%S")
                values.append((
                    symbol,
                    date,
                    price["open"],
                    price["high"],
                    price["low"],
                    price["close"],
                    price.get("volume"),
                ))

            query = """
                INSERT INTO five_min_prices (symbol, date, open, high, low, close, volume)
                VALUES %s
                ON CONFLICT (symbol, date) DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    volume = EXCLUDED.volume
            """
            execute_values(cur, query, values)
            inserted = cur.rowcount
            conn.commit()
    finally:
        conn.close()

    return inserted


def get_five_min_max_date(symbol: str):
    """Get latest five_min_prices timestamp for a symbol, or None."""
    conn = psycopg2.connect(**Config.get_db_params())
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT MAX(date) FROM five_min_prices WHERE symbol = %s
            """, (symbol,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def get_daily_max_date(symbol: str):
    """Get latest daily_prices date for a symbol, or None."""
    conn = psycopg2.connect(**Config.get_db_params())
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT MAX(date) FROM daily_prices WHERE symbol = %s
            """, (symbol,))
            row = cur.fetchone()
            return row[0] if row else None
    finally:
        conn.close()


def get_latest_price(symbol: str) -> Optional[Dict[str, Any]]:
    """Get the most recent price for a symbol."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT symbol, date, open, high, low, close, volume
                FROM hourly_prices
                WHERE symbol = %s
                ORDER BY date DESC
                LIMIT 1
            """, (symbol,))
            
            row = cur.fetchone()
            if row:
                return {
                    "symbol": row[0],
                    "date": row[1],
                    "open": float(row[2]),
                    "high": float(row[3]),
                    "low": float(row[4]),
                    "close": float(row[5]),
                    "volume": float(row[6]) if row[6] else None,
                }
            return None
    finally:
        conn.close()


def get_price_count(symbol: str) -> int:
    """Get the total number of price records for a symbol."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT COUNT(*) FROM hourly_prices WHERE symbol = %s",
                (symbol,)
            )
            return cur.fetchone()[0]
    finally:
        conn.close()


def setup_database():
    """Full database setup: create database and tables."""
    print("Setting up database...")
    create_database()
    create_tables()
    print("Database setup complete!")


# Symbol management functions

def get_tracked_symbols() -> List[Dict[str, Any]]:
    """Get all tracked symbols with their stats."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT 
                    ts.id,
                    ts.symbol,
                    ts.name,
                    ts.is_active,
                    ts.created_at,
                    ts.last_fetched_at,
                    COALESCE(hp.record_count, 0) as record_count,
                    hp.latest_price,
                    hp.latest_date
                FROM tracked_symbols ts
                LEFT JOIN (
                    SELECT 
                        symbol,
                        COUNT(*) as record_count,
                        (SELECT close FROM hourly_prices hp2 
                         WHERE hp2.symbol = hourly_prices.symbol 
                         ORDER BY date DESC LIMIT 1) as latest_price,
                        MAX(date) as latest_date
                    FROM hourly_prices
                    GROUP BY symbol
                ) hp ON ts.symbol = hp.symbol
                ORDER BY ts.created_at ASC
            """)
            
            rows = cur.fetchall()
            return [{
                "id": row[0],
                "symbol": row[1],
                "name": row[2],
                "is_active": row[3],
                "created_at": row[4].isoformat() if row[4] else None,
                "last_fetched_at": row[5].isoformat() if row[5] else None,
                "record_count": row[6],
                "latest_price": float(row[7]) if row[7] else None,
                "latest_date": row[8].isoformat() if row[8] else None,
            } for row in rows]
    finally:
        conn.close()


def add_symbol(symbol: str, name: str = None) -> Dict[str, Any]:
    """Add a new symbol to track."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                INSERT INTO tracked_symbols (symbol, name)
                VALUES (%s, %s)
                ON CONFLICT (symbol) DO UPDATE SET
                    name = COALESCE(EXCLUDED.name, tracked_symbols.name),
                    is_active = TRUE
                RETURNING id, symbol, name, is_active, created_at
            """, (symbol.upper(), name))
            
            row = cur.fetchone()
            conn.commit()
            
            return {
                "id": row[0],
                "symbol": row[1],
                "name": row[2],
                "is_active": row[3],
                "created_at": row[4].isoformat() if row[4] else None,
            }
    finally:
        conn.close()


def remove_symbol(symbol: str) -> bool:
    """Remove a symbol from tracking (soft delete by setting inactive)."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                DELETE FROM tracked_symbols WHERE symbol = %s
            """, (symbol.upper(),))
            deleted = cur.rowcount > 0
            conn.commit()
            return deleted
    finally:
        conn.close()


def update_symbol_fetched(symbol: str):
    """Update the last_fetched_at timestamp for a symbol."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE tracked_symbols 
                SET last_fetched_at = CURRENT_TIMESTAMP
                WHERE symbol = %s
            """, (symbol.upper(),))
            conn.commit()
    finally:
        conn.close()


def get_all_symbols_with_prices() -> List[str]:
    """Get all unique symbols that have price data."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT DISTINCT symbol FROM hourly_prices ORDER BY symbol")
            return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def seed_default_symbols():
    """Ensure curated symbols exist and are active."""
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        with conn.cursor() as cur:
            inserted_or_updated = 0
            for symbol, name in CURATED_SYMBOLS:
                cur.execute("""
                    INSERT INTO tracked_symbols (symbol, name, is_active)
                    VALUES (%s, %s, TRUE)
                    ON CONFLICT (symbol) DO UPDATE SET
                        name = COALESCE(EXCLUDED.name, tracked_symbols.name),
                        is_active = TRUE
                """, (symbol, name))
                inserted_or_updated += 1

            conn.commit()
            print(f"Ensured {inserted_or_updated} curated symbols are present/active.")
    finally:
        conn.close()


def get_volatility_metrics(symbol: str) -> Dict[str, Any]:
    """
    Calculate price volatility over various time windows (24h, 7d, 30d).
    Volatility is measured as the standard deviation of hourly returns.
    
    Args:
        symbol: The crypto symbol (e.g., 'BTCUSD')
        
    Returns:
        Dictionary with volatility metrics for each time window
    """
    conn = psycopg2.connect(**Config.get_db_params())
    
    try:
        import math
        from datetime import datetime, timedelta
        
        with conn.cursor() as cur:
            # Get current time
            now = datetime.utcnow()
            
            # Define time windows (in hours for consistency with hourly data)
            windows = {
                '24h': 24,
                '7d': 168,  # 7 * 24
                '30d': 720  # 30 * 24
            }
            
            results = {}
            
            for window_name, hours in windows.items():
                cutoff_date = now - timedelta(hours=hours)
                
                # Fetch prices for this window, ordered by date
                cur.execute("""
                    SELECT close, date
                    FROM hourly_prices
                    WHERE symbol = %s AND date >= %s
                    ORDER BY date ASC
                """, (symbol, cutoff_date))
                
                rows = cur.fetchall()
                
                if len(rows) < 2:
                    results[window_name] = {
                        'volatility': None,
                        'annualized_volatility': None,
                        'mean_return': None,
                        'data_points': len(rows),
                        'period_start': None,
                        'period_end': None
                    }
                    continue
                
                # Calculate hourly returns
                returns = []
                for i in range(1, len(rows)):
                    prev_price = float(rows[i-1][0])
                    curr_price = float(rows[i][0])
                    if prev_price > 0:
                        ret = (curr_price - prev_price) / prev_price
                        returns.append(ret)
                
                if not returns:
                    results[window_name] = {
                        'volatility': None,
                        'annualized_volatility': None,
                        'mean_return': None,
                        'data_points': len(rows),
                        'period_start': rows[0][1].isoformat() if rows else None,
                        'period_end': rows[-1][1].isoformat() if rows else None
                    }
                    continue
                
                # Calculate mean return
                mean_return = sum(returns) / len(returns)
                
                # Calculate variance (average of squared deviations)
                variance = sum((r - mean_return) ** 2 for r in returns) / len(returns)
                
                # Standard deviation (volatility)
                volatility = math.sqrt(variance)
                
                # Annualized volatility (assuming 24 hours per day, 365 days per year)
                # sqrt(hours_per_year) * hourly_volatility
                hours_per_year = 24 * 365
                annualized_volatility = volatility * math.sqrt(hours_per_year)
                
                results[window_name] = {
                    'volatility': round(volatility * 100, 4),  # Convert to percentage
                    'annualized_volatility': round(annualized_volatility * 100, 2),  # Convert to percentage
                    'mean_return': round(mean_return * 100, 4),  # Convert to percentage
                    'data_points': len(rows),
                    'period_start': rows[0][1].isoformat() if rows else None,
                    'period_end': rows[-1][1].isoformat() if rows else None
                }
            
            return results
            
    finally:
        conn.close()


def get_tracked_indexes() -> List[Dict[str, Any]]:
    """Get all active tracked market indexes."""
    conn = psycopg2.connect(**Config.get_db_params())
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    ti.id, ti.symbol, ti.name, ti.is_active,
                    ti.created_at, ti.last_fetched_at,
                    COALESCE(hp.record_count, 0) as record_count
                FROM tracked_indexes ti
                LEFT JOIN (
                    SELECT symbol, COUNT(*) as record_count
                    FROM hourly_prices GROUP BY symbol
                ) hp ON ti.symbol = hp.symbol
                WHERE ti.is_active = TRUE
                ORDER BY ti.created_at ASC
            """)
            rows = cur.fetchall()
            return [{
                "id": row[0],
                "symbol": row[1],
                "name": row[2],
                "is_active": row[3],
                "created_at": row[4].isoformat() if row[4] else None,
                "last_fetched_at": row[5].isoformat() if row[5] else None,
                "record_count": row[6],
            } for row in rows]
    finally:
        conn.close()


def seed_default_indexes():
    """Ensure all default market indexes are present in tracked_indexes."""
    default_indexes = [
        ("^GSPC",     "S&P 500"),
        ("^DJI",      "Dow Jones"),
        ("^IXIC",     "NASDAQ"),
        ("^RUT",      "Russell 2000"),
        ("^FTSE",     "FTSE 100"),
        ("^N225",     "Nikkei 225"),
        ("^HSI",      "Hang Seng"),
        ("^STOXX50E", "EURO STOXX 50"),
    ]
    conn = psycopg2.connect(**Config.get_db_params())
    try:
        with conn.cursor() as cur:
            for symbol, name in default_indexes:
                cur.execute("""
                    INSERT INTO tracked_indexes (symbol, name)
                    VALUES (%s, %s)
                    ON CONFLICT (symbol) DO NOTHING
                """, (symbol, name))
            conn.commit()
            print(f"Seeded {len(default_indexes)} default indexes.")
    finally:
        conn.close()


def update_index_fetched(symbol: str):
    """Update the last_fetched_at timestamp for an index."""
    conn = psycopg2.connect(**Config.get_db_params())
    try:
        with conn.cursor() as cur:
            cur.execute("""
                UPDATE tracked_indexes
                SET last_fetched_at = CURRENT_TIMESTAMP
                WHERE symbol = %s
            """, (symbol,))
            conn.commit()
    finally:
        conn.close()


if __name__ == "__main__":
    setup_database()
