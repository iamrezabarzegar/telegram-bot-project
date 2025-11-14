import os
from pydantic_settings import BaseSettings
from pydantic import Field
from typing import List, Set

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Settings(BaseSettings):

    bot_token: str = Field(..., env="BOT_TOKEN")

    admin_ids: str = Field(..., env="ADMIN_IDS")

    database_url: str = Field(..., env="DATABASE_URL")

    @property
    def admin_ids_set(self) -> Set[int]:

        try:
            return {int(admin_id.strip()) for admin_id in self.admin_ids.split(',')}
        except ValueError as e:
            raise ValueError(f"Invalid ADMIN_IDS format. Expected comma-separated integers. Error: {e}")

    class Config:
        env_file = os.path.join(BASE_DIR, '.env')
        env_file_encoding = 'utf-8'
        extra = 'ignore'


settings = Settings()

if __name__ == "__main__":
    print("Settings loaded:")
    print(f"Bot Token: {settings.bot_token[:4]}...")
    print(f"Admin IDs: {settings.admin_ids_set}")
    print(f"Database URL: {settings.database_url}")