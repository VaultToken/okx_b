import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Settings:
    api_key: str = os.getenv("OKX_API_KEY", "")
    secret_key: str = os.getenv("OKX_SECRET_KEY", "")
    passphrase: str = os.getenv("OKX_PASSPHRASE", "")
    base_url: str = os.getenv("OKX_BASE_URL", "https://us.okx.com")
    demo: bool = os.getenv("OKX_DEMO", "true").strip().lower() == "true"

settings = Settings()
missing = [key for key, value in [
    ("OKX_API_KEY", settings.api_key),
    ("OKX_SECRET_KEY", settings.secret_key),
    ("OKX_PASSPHRASE", settings.passphrase),
] if not value]
if missing:
    raise RuntimeError("Missing in .env: " + ", ".join(missing)
                       + ". Copy .env.example to .env and fill in your credentials.")
