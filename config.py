import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(dotenv_path=Path(__file__).parent / ".env")

class Settings:
    admin_server_port: int = int(os.getenv("ADMIN_SERVER_PORT", "8000"))
    agentdna_api_key: str = os.getenv("AGENTDNA_API_KEY", "")
    agentdna_chain_url: str = os.getenv("AGENTDNA_CHAIN_URL", "")
    database_url: str = os.getenv("DATABASE_URL", "")
    # Shared secret that trusted services send in the X-Service-Key header.
    service_api_key: str = os.getenv("SERVICE_API_KEY", "").strip()
    jwt_secret: str = os.getenv("JWT_SECRET", "")
    jwt_expiry_minutes: int = int(os.getenv("JWT_EXPIRY_MINUTES", "10000"))
    # Comma-separated list of browser origins allowed to call the API (CORS).
    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "*").split(",")
        if o.strip()
    ]
    agentdna_config_dir: str = str(os.getenv("AGENTDNA_CONFIG_DIR", ""))
    is_cbac_enabled: bool = os.getenv("IS_CBAC_ENABLED", "false").strip().lower() in ("1", "true", "yes")
    cbac_url: str = os.getenv("CBAC_URL", "").rstrip("/")
    # Key for CBAC's policy endpoints, sent as X-CBAC-Key.
    cbac_policy_key: str = os.getenv("CBAC_POLICY_KEY", "").strip()

settings = Settings()
