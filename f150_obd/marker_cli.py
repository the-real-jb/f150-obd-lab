from __future__ import annotations

import argparse
import json

from .markers import MarkerWriter


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Add a timestamped session marker")
    parser.add_argument("--session-dir", required=True)
    parser.add_argument("--session-id")
    parser.add_argument("--name", required=True)
    parser.add_argument("--note")
    args = parser.parse_args(argv)
    event = MarkerWriter(args.session_dir, args.session_id).write(args.name, args.note)
    print(json.dumps(event, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
