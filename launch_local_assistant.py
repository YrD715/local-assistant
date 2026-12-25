"""Absolute-path entry point for source-tree shortcuts; requires the project venv."""

from local_assistant.bootstrap import main

if __name__ == "__main__":
    raise SystemExit(main())
