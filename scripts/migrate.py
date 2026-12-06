from instagram_automation.config import Settings
from instagram_automation.database import PostgresStore
from instagram_automation.pipeline import MIGRATION

if __name__ == "__main__":
    settings = Settings.from_env()
    PostgresStore(settings.database_url).migrate(MIGRATION)
    print("Schema migration applied.")
