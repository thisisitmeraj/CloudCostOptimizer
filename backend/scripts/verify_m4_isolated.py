"""Run migrations and backend tests against the precreated disposable M4 database."""
import os
import subprocess
import sys


def main() -> None:
    url = os.environ["DATABASE_URL"]
    os.environ["DATABASE_URL"] = url.rsplit("/", 1)[0] + "/costoptimizer_m4_test"
    os.environ["M3A_TEST_DATABASE"] = "1"
    for command in (
        ["alembic", "upgrade", "head"],
        ["alembic", "check"],
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
    ):
        subprocess.run(command, check=True)


if __name__ == "__main__":
    main()
