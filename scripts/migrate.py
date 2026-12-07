from instagram_automation.config import Settings
from instagram_automation.database import PostgresStore
from instagram_automation.pipeline import MIGRATIONS_DIR

if __name__ == "__main__":
    settings = Settings.from_env()
    result = PostgresStore(settings.database_url).migrate(MIGRATIONS_DIR)
    print(result)
