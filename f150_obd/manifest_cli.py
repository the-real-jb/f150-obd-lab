from __future__ import annotations

import argparse
import json
from pathlib import Path

from .session_manifest import SessionManifest


def _manifest(args: argparse.Namespace) -> SessionManifest:
    return SessionManifest(
        args.session_dir,
        args.repo_root,
        session_id=args.session_id,
        app_version=args.app_version,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage an f150-obd session manifest")
    parser.add_argument("action", choices=("init", "update", "finalize"))
    parser.add_argument("--session-dir", required=True)
    parser.add_argument("--repo-root", required=True)
    parser.add_argument("--session-id")
    parser.add_argument("--app-version", default="0.2.1")
    parser.add_argument("--adapter-identity")
    parser.add_argument("--adapter-stable-id")
    parser.add_argument("--adapter-device")
    parser.add_argument("--host-baud", type=int)
    parser.add_argument("--vehicle-protocol")
    parser.add_argument("--can-bitrate", type=int)
    parser.add_argument("--vin")
    args = parser.parse_args(argv)

    manifest = _manifest(args)
    if args.action == "init":
        if manifest.path.exists():
            data = json.loads(manifest.path.read_text(encoding="utf-8"))
        else:
            data = manifest.initialize()
    elif args.action == "update":
        data = manifest.update(
            adapter_identity=args.adapter_identity,
            adapter_stable_id=args.adapter_stable_id,
            adapter_device=args.adapter_device,
            host_baud=args.host_baud,
            vehicle_protocol=args.vehicle_protocol,
            can_bitrate=args.can_bitrate,
            vin=args.vin,
        )
    else:
        data = manifest.finalize()
    print(json.dumps(data, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
