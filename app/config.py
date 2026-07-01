import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME = "Drishti — Category Intelligence"
    APP_ENV = os.getenv("APP_ENV", "development")
    DEBUG = os.getenv("DEBUG", "False").lower() == "true"

    SAMBA_API_KEYS = [
        k for k in [
            os.getenv("SAMBA_API_KEY_1"),
            os.getenv("SAMBA_API_KEY_2"),
            os.getenv("SAMBA_API_KEY_3"),
            os.getenv("SAMBA_API_KEY_4"),
            os.getenv("SAMBA_API_KEY_5"),
        ]
        if k
    ]

    SAMBA_MODEL = os.getenv("SAMBA_MODEL", "Meta-Llama-3.3-70B-Instruct")
    SAMBA_URL = os.getenv("SAMBA_URL", "https://api.sambanova.ai/v1/chat/completions")


settings = Settings()
