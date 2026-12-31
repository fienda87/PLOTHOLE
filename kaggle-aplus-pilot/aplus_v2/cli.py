from __future__ import annotations

import argparse
import json
import sys

from .config import MODE_TOKENS, default_config
from .runner import SafetyBlock, cmd_execute, cmd_plan, cmd_preflight, cmd_validate


def _dump(value) -> None:
    json.dump(value, sys.stdout, ensure_ascii=False, indent=2, allow_nan=False)
    sys.stdout.write("\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="aplus_v2", description="A+ segmented pipeline; plan-first and locked by default")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("validate", "preflight", "plan"):
        p = sub.add_parser(name)
        p.add_argument("--config", required=True)
        p.add_argument("--repo-root", default=None)
        p.add_argument("--manifest", default=None, help="explicit manifest path; relative paths resolve from CODE_ROOT")
        if name == "plan":
            p.add_argument("--n-groups", type=int, default=None, help="hypothetical count only; never used for execution")
    ex = sub.add_parser("execute", help="explicit, per-mode execution; locked configs stay blocked")
    ex.add_argument("--config", required=True)
    ex.add_argument("--repo-root", default=None)
    ex.add_argument("--manifest", default=None, help="explicit manifest path; relative paths resolve from CODE_ROOT")
    ex.add_argument("--mode", choices=sorted(MODE_TOKENS), required=True)
    ex.add_argument("--group-id", default=None)
    ex.add_argument("--all-remaining", action="store_true")
    ex.add_argument("--execute", action="store_true")
    ex.add_argument("--confirm", default=None)
    dc = sub.add_parser("dump-default-config")
    dc.add_argument("--profile", choices=["pilot_existing", "pilot_diagnostic_session", "e2_pretest", "main_pending"], default="pilot_diagnostic_session")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(sys.argv[1:] if argv is None else argv)
    try:
        if args.command == "validate":
            result = cmd_validate(args.config, args.repo_root, args.manifest)
        elif args.command == "preflight":
            result = cmd_preflight(args.config, args.repo_root, args.manifest)
        elif args.command == "plan":
            result = cmd_plan(args.config, args.n_groups, args.repo_root, args.manifest)
        elif args.command == "dump-default-config":
            _dump(default_config(args.profile))
            return 0
        else:
            result = cmd_execute(args.config, mode=args.mode, execute=args.execute,
                                 confirm_training=args.confirm, group_id=args.group_id,
                                 all_remaining=args.all_remaining, repo_root=args.repo_root,
                                 manifest_override=args.manifest)
        _dump(result)
        return 0 if result.get("ok") else 2
    except (SafetyBlock, PermissionError, FileNotFoundError, ValueError) as exc:
        _dump({"ok": False, "error_type": type(exc).__name__, "error": str(exc)})
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
