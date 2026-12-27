"""Publish the binding receipt without running the live strategy."""

from os import getenv
from pathlib import Path


def main():
    source = Path(getenv("MAKEFUN_BOT_DIR", Path(__file__).resolve().parent))
    destination = Path(getenv("MAKEFUN_OUTPUT_DIR", "/output"))
    receipt = source / "PREDICTED.json"
    destination.mkdir(parents=True, exist_ok=True)
    (destination / receipt.name).write_bytes(receipt.read_bytes())


if __name__ == "__main__":
    main()
