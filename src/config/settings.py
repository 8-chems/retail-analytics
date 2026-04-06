from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql+asyncpg://retail:retail@db:5432/retail_db"
    DATABASE_URL_SYNC: str = "postgresql://retail:retail@db:5432/retail_db"
    API_KEY: str = "retail-demo-key-2024"
    MLFLOW_TRACKING_URI: str = "http://mlflow:5001"
    ENVIRONMENT: str = "development"

    class Config:
        env_file = ".env"


settings = Settings()
