"""Financial Modeling Prep API client for fetching crypto prices."""

import requests
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
from config import Config


class FMPClient:
    """Client for the Financial Modeling Prep API."""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or Config.FMP_API_KEY
        self.base_url = Config.FMP_BASE_URL
    
    def get_hourly_prices(self, symbol: str = "BTCUSD") -> List[Dict[str, Any]]:
        """
        Fetch hourly price data for a crypto symbol.
        
        Args:
            symbol: The crypto trading pair (default: BTCUSD)
            
        Returns:
            List of price dictionaries with date, open, high, low, close, volume
        """
        url = f"{self.base_url}/historical-chart/1hour"
        params = {
            "symbol": symbol,
            "apikey": self.api_key,
        }
        
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            if isinstance(data, list):
                print(f"Fetched {len(data)} hourly price records for {symbol}")
                return data
            elif isinstance(data, dict) and "error" in data:
                print(f"API Error: {data.get('error', 'Unknown error')}")
                return []
            else:
                print(f"Unexpected response format: {type(data)}")
                return []
                
        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return []
        except ValueError as e:
            print(f"Failed to parse JSON response: {e}")
            return []


    def get_5min_prices(self, symbol: str, keep_only_full_hours: bool = True) -> List[Dict[str, Any]]:
        """
        Fetch 5-minute price data for a symbol.

        When keep_only_full_hours is True (default), only candles whose timestamp
        falls exactly on a full hour (:00) are returned.  This aligns index prices
        with crypto hourly prices so both series share the same timestamps.

        Date strings from FMP have the format "YYYY-MM-DD HH:MM:SS";
        minutes live at characters [14:16].
        """
        url = f"{self.base_url}/historical-chart/5min"
        params = {"symbol": symbol, "apikey": self.api_key}

        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list):
                if isinstance(data, dict) and "error" in data:
                    print(f"API Error: {data.get('error', 'Unknown error')}")
                else:
                    print(f"Unexpected response format: {type(data)}")
                return []

            if keep_only_full_hours:
                # "YYYY-MM-DD HH:MM:SS" — minutes are at index 14:16
                filtered = [r for r in data if r.get("date", "")[14:16] == "00"]
                print(
                    f"Fetched {len(data)} 5-min records for {symbol}, "
                    f"kept {len(filtered)} full-hour candles"
                )
                return filtered

            print(f"Fetched {len(data)} 5-min records for {symbol}")
            return data

        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return []
        except ValueError as e:
            print(f"Failed to parse JSON response: {e}")
            return []

    def get_daily_eod_full(self, symbol: str, years_back: int = 5) -> List[Dict[str, Any]]:
        """
        Fetch daily EOD price history and keep only the last N years.

        Endpoint:
          /historical-price-eod/full
        """
        url = f"{self.base_url}/historical-price-eod/full"
        params = {"symbol": symbol, "apikey": self.api_key}
        cutoff_date = datetime.utcnow().date() - timedelta(days=365 * years_back)

        try:
            response = requests.get(url, params=params, timeout=45)
            response.raise_for_status()
            data = response.json()

            if not isinstance(data, list):
                if isinstance(data, dict) and "error" in data:
                    print(f"API Error: {data.get('error', 'Unknown error')}")
                else:
                    print(f"Unexpected response format: {type(data)}")
                return []

            filtered = []
            for row in data:
                date_raw = row.get("date")
                if not date_raw:
                    continue
                # Accept both "YYYY-MM-DD" and "YYYY-MM-DD HH:MM:SS"
                day = date_raw[:10]
                try:
                    d = datetime.strptime(day, "%Y-%m-%d").date()
                except ValueError:
                    continue
                if d >= cutoff_date:
                    filtered.append(row)

            print(
                f"Fetched {len(data)} EOD records for {symbol}, "
                f"kept {len(filtered)} for last {years_back}y"
            )
            return filtered

        except requests.exceptions.RequestException as e:
            print(f"Request failed: {e}")
            return []
        except ValueError as e:
            print(f"Failed to parse JSON response: {e}")
            return []


def fetch_btc_prices() -> List[Dict[str, Any]]:
    """Convenience function to fetch BTC/USD hourly prices."""
    client = FMPClient()
    return client.get_hourly_prices("BTCUSD")


if __name__ == "__main__":
    # Test the API
    prices = fetch_btc_prices()
    if prices:
        print(f"\nSample price data:")
        print(f"  Date: {prices[0]['date']}")
        print(f"  Open: ${prices[0]['open']:,.2f}")
        print(f"  High: ${prices[0]['high']:,.2f}")
        print(f"  Low: ${prices[0]['low']:,.2f}")
        print(f"  Close: ${prices[0]['close']:,.2f}")
        print(f"  Volume: {prices[0]['volume']:,.2f}")
