# Automatic Price Updates

## Overview

The application now includes an automatic price update scheduler that fetches current prices for all tracked symbols every hour.

## How It Works

### Background Scheduler

- Uses **APScheduler** library to run background tasks
- Automatically starts when the Flask application starts
- Runs independently without blocking the main application

### Update Frequency

- **Interval**: Every 1 hour
- **First Run**: Immediately upon application startup
- **Active Symbols Only**: Only updates symbols where `is_active = TRUE`

### Update Process

For each tracked symbol:
1. Fetches latest hourly price data from Financial Modeling Prep API
2. Inserts/updates records in the database (handles duplicates automatically)
3. Updates the `last_fetched_at` timestamp for the symbol
4. Logs success or errors to console

## Configuration

### Scheduler Settings

Located in `scheduler.py`:

```python
scheduler.add_job(
    func=update_all_prices,
    trigger="interval",
    hours=1,  # Update frequency
    id="update_prices",
    name="Update crypto prices",
    replace_existing=True,
    next_run_time=datetime.now()  # Run immediately on startup
)
```

### Modifying Update Frequency

To change how often prices update, modify the `hours` parameter:

```python
hours=1    # Every hour (default)
hours=2    # Every 2 hours
minutes=30 # Every 30 minutes
```

## Manual Triggers

You can also manually trigger price updates via:

### API Endpoint

```bash
# Update all symbols
POST /api/symbols/fetch-all

# Update specific symbol
POST /api/symbols/fetch/<symbol>
```

### Settings Page

- Navigate to `/settings`
- Click "Fetch All Prices" button

## Monitoring

### Console Logs

The scheduler provides detailed logging:

```
[SCHEDULER] Starting price update at 2025-12-13 10:00:00
[SCHEDULER] Updating 5 symbols: ['BTCUSD', 'ETHUSD', ...]
[SCHEDULER] Fetching prices for BTCUSD...
[SCHEDULER] ✓ BTCUSD: Fetched 300 records, inserted/updated 50
[SCHEDULER] Update complete: 5 successful, 0 errors
```

### Database Tracking

Check `last_fetched_at` column in `tracked_symbols` table to see when each symbol was last updated.

## Production Deployment

### On Render

The scheduler will automatically start when the web service starts. No additional configuration needed.

### Important Notes

1. **Single Instance**: Scheduler runs in the same process as the Flask app
2. **Restart Behavior**: Scheduler restarts when the app restarts
3. **API Rate Limits**: Be mindful of API rate limits when adding many symbols
4. **Resource Usage**: Minimal - runs in background thread

## Disabling the Scheduler

To temporarily disable automatic updates, comment out the scheduler initialization in `app.py`:

```python
# Start the background scheduler for automatic price updates
# try:
#     scheduler = start_scheduler()
#     print("[STARTUP] Price update scheduler initialized successfully!")
# except Exception as e:
#     print(f"[STARTUP WARNING] Failed to start scheduler: {e}")
```

## Troubleshooting

### Scheduler Not Running

Check console logs for:
- `[SCHEDULER] Background scheduler started`
- `[STARTUP] Price update scheduler initialized successfully!`

### Updates Failing

Look for error messages:
- `[SCHEDULER] ✗ SYMBOL: Error - ...`
- Check API key is valid
- Verify network connectivity
- Check API rate limits

### Performance Issues

If experiencing issues:
1. Reduce update frequency (change `hours` parameter)
2. Limit number of tracked symbols
3. Check API response times

