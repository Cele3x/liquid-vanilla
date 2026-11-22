import os
from dotenv import load_dotenv
from pathlib import Path
import urllib.parse

env_path = Path(__file__).parents[2] / '.env'
load_dotenv(dotenv_path=env_path)


class Settings:
    PROJECT_NAME: str = "Rezept-API"
    PROJECT_VERSION: str = "1.5.0"
    PROJECT_DESCRIPTION: str = "Eine RESTful-API zur Verwaltung von Rezepten"

    BASE_URL: str = "/api/v1"
    ALLOWED_REQUEST_URLS: list = [
        "http://localhost",
        "http://localhost:8000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://localhost:5175",
        "http://192.168.178.78",
        "https://liquid-vanilla.com",
    ]

    MONGO_HOST: str = os.getenv("MONGO_HOST", "localhost")
    MONGO_PORT: int = int(os.getenv("MONGO_PORT", 27017))
    MONGO_USER: str = urllib.parse.quote_plus(os.getenv("MONGO_USER", ""))
    MONGO_PASSWORD: str = urllib.parse.quote_plus(os.getenv("MONGO_PASSWORD", ""))
    MONGO_DATABASE: str = os.getenv("MONGO_DATABASE", "RecipeDB")
    # Database the user is defined in; without it MongoDB looks the user up in
    # MONGO_DATABASE, which fails for users created in "admin".
    MONGO_AUTH_SOURCE: str = os.getenv("MONGO_AUTH_SOURCE", "")
    # Construct MongoDB URL with or without authentication
    if MONGO_USER and MONGO_PASSWORD:
        MONGO_URL = f"mongodb://{MONGO_USER}:{MONGO_PASSWORD}@{MONGO_HOST}:{MONGO_PORT}/{MONGO_DATABASE}"
        if MONGO_AUTH_SOURCE:
            MONGO_URL += f"?authSource={urllib.parse.quote_plus(MONGO_AUTH_SOURCE)}"
    else:
        MONGO_URL = f"mongodb://{MONGO_HOST}:{MONGO_PORT}/{MONGO_DATABASE}"


settings = Settings()
