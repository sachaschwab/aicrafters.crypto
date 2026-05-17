# Crypto Prices Fetcher

Fetches hourly cryptocurrency prices from the Financial Modeling Prep API and stores them in a PostgreSQL database. Features automatic price updates every hour and a web interface for managing tracked cryptocurrencies.

## Prerequisites

- Python 3.8+
- PostgreSQL server running locally (or accessible remotely)

## Setup

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure database connection (optional):**
   
   Create a `.env` file in the project root with your database settings:
   ```
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=crypto_prices
   DB_USER=postgres
   DB_PASSWORD=your_password
   ```
   
   Default values will be used if `.env` is not present.

3. **Setup the database:**
   ```bash
   python main.py --setup
   ```

## Usage

### Run the Web Application

```bash
python app.py
```

This will:
- Start the Flask web server at http://localhost:5050
- Initialize the database (if needed)
- **Automatically start the price update scheduler** that fetches prices every hour

### Access the Application

- **Main Dashboard**: http://localhost:5050 - View price charts and statistics
- **Settings Page**: http://localhost:5050/settings - Manage tracked symbols

### Automatic Price Updates

The application includes a **background scheduler** that automatically:
- Updates prices for all tracked symbols **every hour**
- Runs immediately on startup
- Logs all updates to the console

See `SCHEDULER_INFO.md` for detailed documentation on the automatic price update system.

### Command Line Usage (Legacy)

You can still use the CLI scripts for manual operations:

```bash
# Fetch BTC/USD prices
python main.py

# Fetch a different symbol
python main.py --symbol ETHUSD

# Setup database only
python main.py --setup
```

## Database Schema

The `hourly_prices` table stores:

| Column     | Type          | Description                    |
|------------|---------------|--------------------------------|
| id         | SERIAL        | Primary key                    |
| symbol     | VARCHAR(20)   | Trading pair (e.g., BTCUSD)    |
| date       | TIMESTAMP     | Price timestamp                |
| open       | DECIMAL(20,8) | Opening price                  |
| high       | DECIMAL(20,8) | Highest price                  |
| low        | DECIMAL(20,8) | Lowest price                   |
| close      | DECIMAL(20,8) | Closing price                  |
| volume     | DECIMAL(30,8) | Trading volume                 |
| created_at | TIMESTAMP     | Record creation timestamp      |

## API

Uses the [Financial Modeling Prep API](https://financialmodelingprep.com/) for historical crypto data.

## Tests

Run focused analytics tests with Node's built-in runner:

```bash
node --test tests/*.test.js
```

## Deployment to Render

### Prerequisites
- GitHub account with this repository
- Render account (free tier works)
- PostgreSQL database on Render (already set up)

### Steps

1. **Configure the Web Service on Render:**
   
   In your Render dashboard for the web service:
   - **Build Command:** `./render-build.sh`
   - **Start Command:** `gunicorn app:app`
   - **Environment:** Python 3

2. **Set Environment Variables:**
   
   In the Render dashboard, go to your web service → Environment, and add these **required** variables:
   
   ```
   DATABASE_URL=<Copy from your Render PostgreSQL Dashboard - Internal Database URL>
   FMP_API_KEY=<Your API key from https://financialmodelingprep.com/>
   FLASK_ENV=production
   ```
   
   **Important:** Never commit these values to your repository. Keep them only in Render's environment variables.

3. **Make the build script executable (if needed):**
   
   Run locally before pushing:
   ```bash
   chmod +x render-build.sh
   git add render-build.sh
   git commit -m "Make build script executable"
   git push
   ```

4. **Deploy:**
   
   Render will automatically deploy when you push to your connected branch (usually `main` or `master`).

### Troubleshooting

- **Database Connection Issues:** Verify the DATABASE_URL in environment variables matches your Render PostgreSQL instance
- **Build Failures:** Check the build logs in Render dashboard
- **Port Issues:** Render automatically sets the PORT environment variable; the app is configured to use it

### Manual Database Setup (if needed)

If the automatic setup doesn't work, you can connect to your Render PostgreSQL instance using the connection details from your Render PostgreSQL dashboard. The build script will automatically create all necessary tables and indexes.
