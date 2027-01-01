"""All settings come from environment variables. Nothing secret in code."""
import os
from dataclasses import dataclass, field


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Config:
    port: int = field(default_factory=lambda: _env_int("PORT", 8000))
    db_path: str = field(default_factory=lambda: os.environ.get("DB_PATH", "pocket.db"))
    # Sprites API. Empty token = local mock mode, one folder per user.
    sprites_token: str = field(default_factory=lambda: os.environ.get("SPRITES_TOKEN", ""))
    sprites_api: str = field(
        default_factory=lambda: os.environ.get("SPRITES_API_URL", "https://api.sprites.dev")
    )
    sprite_prefix: str = field(
        default_factory=lambda: os.environ.get("SPRITE_PREFIX", "pocket-")
    )
    mock_dir: str = field(default_factory=lambda: os.environ.get("MOCK_DIR", "mock-sprites"))
    # Abuse limits for the public demo.
    max_sprites: int = field(default_factory=lambda: _env_int("MAX_SPRITES", 50))
    max_upload_mb: int = field(default_factory=lambda: _env_int("MAX_UPLOAD_MB", 25))
    # Free model quota is small, so keep the daily ask limit modest.
    max_runs_per_day: int = field(default_factory=lambda: _env_int("MAX_RUNS_PER_DAY", 10))
    session_days: int = field(default_factory=lambda: _env_int("SESSION_DAYS", 30))


config = Config()
