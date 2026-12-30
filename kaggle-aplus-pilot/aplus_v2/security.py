from __future__ import annotations

from dataclasses import dataclass
import secrets


@dataclass(frozen=True)
class ExecutionPermit:
    mode: str
    profile: str
    run_id: str
    nonce: str


def _issue_permit(mode: str, profile: str, run_id: str) -> ExecutionPermit:
    return ExecutionPermit(mode, profile, run_id, secrets.token_hex(24))


def require_permit(permit: ExecutionPermit | None, modes: set[str]) -> None:
    if not isinstance(permit, ExecutionPermit) or permit.mode not in modes or len(permit.nonce) < 32:
        raise PermissionError("heavy operation requires a runner-issued execution permit")
