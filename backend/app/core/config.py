from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Database
    database_url: str = "postgresql://tpot_radio:password@localhost:5432/tpot_radio"
    
    # Redis
    redis_url: str = "redis://localhost:6379"
    
    # Audio settings
    max_duration_seconds: int = 600  # 10 minutes max
    supported_formats: list[str] = ["mp3", "wav", "aac", "m4a"]
    download_path: str = "./media/downloads"
    stream_path: str = "./media/streams"
    branding_slate_path: str = "./media/branding/slate.png"
    curation_csv_path: str = "./media/sources/curation.csv"
    
    # API settings
    api_v1_prefix: str = "/api/v1"
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8000"]
    
    # Supabase Auth
    supabase_url: Optional[str] = None  # e.g., https://xyzcompany.supabase.co
    supabase_audience: str = "authenticated"
    
    # Security
    secret_key: str = "your-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    
    # Rate limiting
    submission_rate_limit: int = 10  # submissions per hour per user
    
    class Config:
        env_file = ".env"


settings = Settings()

