"""EDC bridge configuration from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

_MUNICIPAL_DATASET_IDS = frozenset(
    {
        "nestos-municipal-observations",
        "sandanski-municipal-observations",
    }
)

_PEER_BY_PILOT: dict[str, str] = {
    "nestos": "sandanski",
    "sandanski": "nestos",
}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class EdcSettings:
    enabled: bool
    required: bool
    participant_id: str | None
    management_url: str | None
    protocol_url: str | None
    api_key: str | None
    peer_participant_id: str | None
    peer_protocol_url: str | None
    transfer_jwt_secret: str | None
    api_public_url: str

    def is_bootstrap_ready(self) -> bool:
        return bool(self.enabled and self.participant_id and self.management_url)

    def is_configured(self) -> bool:
        return bool(
            self.is_bootstrap_ready()
            and self.transfer_jwt_secret
        )

    def missing_for_bootstrap(self) -> list[str]:
        missing: list[str] = []
        if not self.enabled:
            missing.append("EDC_ENABLED=true")
        if not self.participant_id:
            missing.append("EDC_PARTICIPANT_ID=nestos|sandanski")
        if not self.management_url:
            missing.append("EDC_MANAGEMENT_URL=http://localhost:19181 (or pilot connector URL)")
        return missing

    def missing_for_runtime(self) -> list[str]:
        missing = self.missing_for_bootstrap()
        if not self.transfer_jwt_secret:
            missing.append("EDC_TRANSFER_JWT_SECRET=<long random secret>")
        return missing

    def configuration_error(self) -> str | None:
        """Return an error message when the bridge is enabled but not fully configured."""
        if not self.enabled:
            return None
        missing = self.missing_for_runtime()
        if not missing:
            return None
        return "EDC is enabled but not configured: " + "; ".join(missing)

    def peer_for_pilot(self, pilot: str) -> str | None:
        normalized = pilot.strip().lower()
        if self.peer_participant_id and self.participant_id:
            if normalized == self.participant_id.strip().lower():
                return self.peer_participant_id.strip().lower()
        return _PEER_BY_PILOT.get(normalized)

    def owns_dataset_pilot(self, owner_pilot: str) -> bool:
        if not self.participant_id:
            return False
        return owner_pilot.strip().lower() == self.participant_id.strip().lower()


@lru_cache
def get_edc_settings() -> EdcSettings:  # noqa: PLW0603 — cached env snapshot
    participant = os.environ.get("EDC_PARTICIPANT_ID", "").strip() or None
    peer = os.environ.get("EDC_PEER_PARTICIPANT_ID", "").strip() or None
    if peer is None and participant:
        peer = _PEER_BY_PILOT.get(participant.strip().lower())

    return EdcSettings(
        enabled=_env_bool("EDC_ENABLED", default=True),
        required=_env_bool("EDC_REQUIRED"),
        participant_id=participant,
        management_url=(os.environ.get("EDC_MANAGEMENT_URL") or "").strip() or None,
        protocol_url=(os.environ.get("EDC_PROTOCOL_URL") or "").strip() or None,
        api_key=(os.environ.get("EDC_API_KEY") or "").strip() or None,
        peer_participant_id=peer,
        peer_protocol_url=(os.environ.get("EDC_PEER_PROTOCOL_URL") or "").strip() or None,
        transfer_jwt_secret=(os.environ.get("EDC_TRANSFER_JWT_SECRET") or "").strip() or None,
        api_public_url=(os.environ.get("API_PUBLIC_URL") or "http://localhost:8000").rstrip("/"),
    )


def is_edc_enabled() -> bool:
    return get_edc_settings().is_configured()


def municipal_dataset_ids() -> frozenset[str]:
    return _MUNICIPAL_DATASET_IDS


def clear_edc_settings_cache() -> None:
    get_edc_settings.cache_clear()


def _parse_dotenv(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_repo_dotenv() -> None:
    """Load repo-root ``.env`` into ``os.environ`` (setdefault — does not override)."""
    roots = [
        Path(os.environ.get("REPO_ROOT", "")),
        Path.cwd(),
        Path(__file__).resolve().parents[2],
    ]
    seen: set[Path] = set()
    for root in roots:
        if not root or root in seen:
            continue
        seen.add(root)
        env_path = root / ".env"
        if not env_path.is_file():
            continue
        for key, value in _parse_dotenv(env_path).items():
            os.environ.setdefault(key, value)
        clear_edc_settings_cache()
        return


def asset_id_for_dataset(dataset_id: str) -> str:
    return f"geotwin:{dataset_id}"