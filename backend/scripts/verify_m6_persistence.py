"""Verify workflow migrations against a precreated disposable database."""
import os

from alembic import command
from alembic.config import Config


def main():
    database = os.getenv("M6_TEST_DATABASE", "")
    if not database.startswith("costoptimizer_m6_test"):
        raise RuntimeError("Use a disposable M6 test database")
    url = os.environ["DATABASE_URL"]
    os.environ["DATABASE_URL"] = url.rsplit("/", 1)[0] + "/" + database
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    print("M6 migration upgrade and schema check passed")


if __name__ == "__main__":
    main()
