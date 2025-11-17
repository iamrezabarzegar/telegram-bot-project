import os
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List, Set

# Get the absolute path to the project root directory
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Settings(BaseSettings):
    """
    Settings class to load environment variables from .env file.
    """
    # Bot token from @BotFather
    bot_token: str = Field(..., env="BOT_TOKEN")

    # List of admin Telegram IDs
    admin_ids: str = Field(..., env="ADMIN_IDS")

    # Database connection URL
    database_url: str = Field(..., env="DATABASE_URL")

    # --- NEW: API Secret Key ---
    api_secret_key: str = Field(..., env="API_SECRET_KEY")

    @property
    def admin_ids_set(self) -> Set[int]:
        """
        Processes the comma-separated string of admin IDs into a set of integers.
        """
        try:
            return {int(admin_id.strip()) for admin_id in self.admin_ids.split(',')}
        except ValueError as e:
            raise ValueError(f"Invalid ADMIN_IDS format. Expected comma-separated integers. Error: {e}")

    class Config:
        # Specifies the path to the .env file
        env_file = os.path.join(BASE_DIR, '.env')
        env_file_encoding = 'utf-8'
        extra = 'ignore'  # Ignore extra fields


# Create a single settings instance to be imported elsewhere
settings = Settings()