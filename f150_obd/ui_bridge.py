from __future__ import annotations

import argparse
import csv
import json
import sys

from .formatting import format_result, snapshot_rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Format f150-obd semantic JSON for Gum/Bash")
    parser.add_argument("mode", choices=("result", "snapshot-csv", "maintenance"))
    args = parser.parse_args(argv)
    data = json.load(sys.stdin)
    if args.mode == "result":
        print(format_result(data))
        return 0
    if args.mode == "snapshot-csv":
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(("Metric", "Value"))
        writer.writerows(snapshot_rows(data))
        return 0
    if args.mode == "maintenance":
        if data.get("ok"):
            print("Clear-DTC workflow completed and post-condition readback reports no remaining stored emission DTCs.")
        else:
            reason = data.get("reason") or "post-condition verification failed"
            print(f"Maintenance operation did not complete successfully: {reason}")
        if data.get("remaining_dtcs"):
            print("Remaining DTCs: " + ", ".join(data["remaining_dtcs"]))
        if data.get("audit_file"):
            print("Audit: " + data["audit_file"])
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
