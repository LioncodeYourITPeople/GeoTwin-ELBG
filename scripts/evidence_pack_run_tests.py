#!/usr/bin/env python3
"""Run pytest slices and legal-metadata check; write logs under evidence-pack/."""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "evidence-pack" / "GeoTwin"
PYTHON = ROOT / ".venv" / "bin" / "python"

@dataclass(frozen=True)
class PytestSuite:
    wp: str
    slug: str
    args: list[str]


SUITES: tuple[PytestSuite, ...] = (
    PytestSuite("WP1_Management", "pytest_full", ["tests/"]),
    PytestSuite("WP2_Requirements_Architecture", "pilot_scope_pytest", ["tests/test_pilot_scope.py"]),
    PytestSuite(
        "WP3_Data_Interoperability",
        "interop_pytest",
        [
            "tests/test_catalog_api.py",
            "tests/test_ngsi_flow.py",
            "tests/test_edc_bridge.py",
            "tests/test_ldes_api.py",
        ],
    ),
    PytestSuite(
        "WP4_AI_Models_Services",
        "ml_pytest",
        [
            "tests/test_ml_train_infer_smoke.py",
            "tests/test_ml_fairness.py",
            "tests/test_ml_inference.py",
            "tests/test_ml_prediction.py",
            "tests/ml/test_explainability.py",
            "tests/ml/test_governance_transparency.py",
        ],
    ),
    PytestSuite(
        "WP6_Dissemination_Compliance",
        "compliance_pytest",
        [
            "tests/test_gdpr_api.py",
            "tests/test_smoke_hot_endpoints.py",
            "tests/test_quick_wins.py",
        ],
    ),
)


def pythonpath_env() -> dict[str, str]:
    env = os.environ.copy()
    paths = [str(ROOT), str(ROOT / "storage"), str(ROOT / "rest")]
    existing = env.get("PYTHONPATH", "")
    if existing:
        paths.append(existing)
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env


def log_path(wp: str, slug: str, run_date: str, version: str = "v01") -> Path:
    name = f"GeoTwin_{wp.split('_')[0]}_{slug}_{version}_{run_date}.log"
    return PACK / wp / "03_Evidence_and_Test_Results" / name


def parse_summary(stdout: str) -> str:
    for line in reversed(stdout.splitlines()):
        stripped = line.strip().strip("=").strip()
        if not stripped:
            continue
        if " in " in stripped and stripped.endswith("s") and re.search(
            r"\d+ (passed|failed|skipped|warnings?)", stripped
        ):
            return stripped
    return "(no pytest summary line)"


def run_pytest(suite: PytestSuite, dest: Path) -> tuple[int, str]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(PYTHON), "-m", "pytest", *suite.args]
    proc = subprocess.run(
        cmd,
        cwd=ROOT,
        env=pythonpath_env(),
        capture_output=True,
        text=True,
    )
    combined = proc.stdout
    if proc.stderr:
        combined = f"{combined}\n{proc.stderr}" if combined else proc.stderr
    dest.write_text(combined, encoding="utf-8")
    return proc.returncode, parse_summary(combined)


def run_legal_metadata(dest: Path) -> tuple[int, str]:
    dest.parent.mkdir(parents=True, exist_ok=True)
    script = ROOT / "catalog" / "validate_legal_metadata.py"
    proc = subprocess.run(
        [str(PYTHON), str(script)],
        cwd=ROOT,
        env=pythonpath_env(),
        capture_output=True,
        text=True,
    )
    combined = proc.stdout
    if proc.stderr:
        combined = f"{combined}\n{proc.stderr}" if combined else proc.stderr
    if proc.returncode == 0 and not combined.strip():
        combined = "OK — all datasets have valid legal metadata\n"
    dest.write_text(combined, encoding="utf-8")
    summary = "OK" if proc.returncode == 0 else "validation failed (see log)"
    return proc.returncode, summary


def write_redaction_verification(run_date: str, rows: list[tuple[str, str]]) -> None:
    path = PACK / f"GeoTwin_REDaction_verification_v01_{run_date}.md"
    lines = [
        f"# Redaction and verification — {run_date}\n",
        "\n## Automated staging\n",
        "\n- Consortium contact emails/phones in copied markdown are passed through\n"
        "  `scripts/evidence_pack_stage_docs.py` redaction (`[email-redacted]`, `[phone-redacted]`).\n"
        "- `.env.example` only — no live `.env` copied.\n",
        "\n## Tests recorded (refreshed by `make evidence.pack`)\n",
        "\n| Log | Result (summary) |\n",
        "| --- | --- |\n",
    ]
    for rel, summary in rows:
        lines.append(f"| `{rel}` | {summary} |\n")
    lines.extend(
        [
            "\n## Screenshot capture\n",
            "\n- Playwright evidence-pack project (`PLAYWRIGHT_MOCK_AUTH=1` by default).\n"
            "- Re-run screenshots only: `make evidence.pack` (after tests) or Playwright step in Makefile.\n",
            "\n## Upload checklist\n",
            "\n- [ ] Spot-check PNGs for accidental credentials\n"
            "- [ ] Upload each `WP*/` tree to matching Drive folder\n"
            "- [ ] Attach submitted PD1–PD4 from Nextcloud to `05_Approved_Outputs` where missing\n",
        ]
    )
    path.write_text("".join(lines), encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--date",
        default=date.today().isoformat(),
        help="YYYY-MM-DD suffix for log filenames (default: today)",
    )
    args = parser.parse_args()
    run_date = args.date

    if not PYTHON.is_file():
        print("Missing .venv; run make install.dev first", file=sys.stderr)
        return 2

    failures = 0
    summary_rows: list[tuple[str, str]] = []

    for suite in SUITES:
        dest = log_path(suite.wp, suite.slug, run_date)
        code, summary = run_pytest(suite, dest)
        rel = dest.relative_to(ROOT)
        print(f"{'FAIL' if code else 'ok'} {rel} — {summary}")
        summary_rows.append((str(rel), summary))
        if code:
            failures += 1

    legal_dest = (
        PACK
        / "WP6_Dissemination_Compliance"
        / "03_Evidence_and_Test_Results"
        / f"GeoTwin_WP6_legal_metadata_v01_{run_date}.log"
    )
    code, summary = run_legal_metadata(legal_dest)
    rel = legal_dest.relative_to(ROOT)
    print(f"{'FAIL' if code else 'ok'} {rel} — {summary}")
    summary_rows.append((str(rel), summary))
    if code:
        failures += 1

    write_redaction_verification(run_date, summary_rows)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())