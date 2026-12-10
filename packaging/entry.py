"""PyInstaller entry point. Frozen workers never enter the GUI or instance manager."""

import multiprocessing
import sys


def main():
    multiprocessing.freeze_support()
    if sys.argv[1:2] == ["--bandit-worker"]:
        from bandit.cli.main import main as bandit_main

        sys.argv = ["bandit", *sys.argv[2:]]
        return bandit_main()
    from app.desktop.launcher import main as launch

    return launch()


if __name__ == "__main__":
    raise SystemExit(main())
