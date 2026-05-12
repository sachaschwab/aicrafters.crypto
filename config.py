"""Configuration management for the crypto prices application."""

import os
from dotenv import load_dotenv
from urllib.parse import urlparse

load_dotenv()


class Config:
    """Application configuration."""
    
    # API Configuration
    FMP_API_KEY = os.getenv("FMP_API_KEY")
    if not FMP_API_KEY:
        raise ValueError("FMP_API_KEY environment variable is required")
    FMP_BASE_URL = "https://financialmodelingprep.com/stable"
    
    # Admin Configuration
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")
    if not ADMIN_PASSWORD:
        raise ValueError("ADMIN_PASSWORD environment variable is required")
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")
    
    # Database Configuration
    # Support both DATABASE_URL (Render) and individual parameters
    DATABASE_URL = os.getenv("DATABASE_URL")
    
    # Debug logging
    print(f"[CONFIG DEBUG] DATABASE_URL is set: {bool(DATABASE_URL)}")
    if DATABASE_URL:
        print(f"[CONFIG DEBUG] DATABASE_URL starts with: {DATABASE_URL[:20]}...")
    
    if DATABASE_URL:
        # Parse DATABASE_URL for Render deployment
        parsed = urlparse(DATABASE_URL)
        DB_HOST = parsed.hostname
        DB_PORT = str(parsed.port) if parsed.port else "5432"
        DB_NAME = parsed.path[1:]  # Remove leading slash
        DB_USER = parsed.username
        DB_PASSWORD = parsed.password
    else:
        # Use individual environment variables for local development
        DB_HOST = os.getenv("DB_HOST", "localhost")
        DB_PORT = os.getenv("DB_PORT", "5432")
        DB_NAME = os.getenv("DB_NAME", "crypto_prices")
        DB_USER = os.getenv("DB_USER", "postgres")
        DB_PASSWORD = os.getenv("DB_PASSWORD", "postgres")
    
    @classmethod
    def get_db_connection_string(cls) -> str:
        """Get PostgreSQL connection string."""
        if cls.DATABASE_URL:
            return cls.DATABASE_URL
        return f"postgresql://{cls.DB_USER}:{cls.DB_PASSWORD}@{cls.DB_HOST}:{cls.DB_PORT}/{cls.DB_NAME}"
    
    @classmethod
    def get_db_params(cls) -> dict:
        """Get database connection parameters."""
        return {
            "host": cls.DB_HOST,
            "port": cls.DB_PORT,
            "dbname": cls.DB_NAME,
            "user": cls.DB_USER,
            "password": cls.DB_PASSWORD,
        }

