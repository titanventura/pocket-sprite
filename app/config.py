"""All settings come from environment variables. Nothing secret in code."""
import os
from dataclasses import dataclass


@dataclass
class Config:
    port: int = int(os.environ.get("PORT", "8000"))
    db_path: str = os.environ.get("DB_PATH", "pocket.db")
    # Sprites API. Empty token = local mock mode, one folder per user.
    sprites_token: str = os.environ.get("SPRITES_TOKEN", "")
    sprites_api: str = os.environ.get("SPRITES_API_URL", "https://api.sprites.dev")
    mock_dir: str = os.environ.get("MOCK_DIR", "mock-sprites")
    # Abuse limits for the public demo.
    max_sprites: int = int(os.environ.get("MAX_SPRITES", "50"))
    max_upload_mb: int = int(os.environ.get("MAX_UPLOAD_MB", "50"))
    max_runs_per_day: int = int(os.environ.get("MAX_RUNS_PER_DAY", "20"))


config = Config()
