#!/usr/bin/env python3
"""Stage redacted documentation into evidence-pack/ (gitignored)."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "evidence-pack" / "GeoTwin"
LDT = Path("/Users/kdesp73/work/repos/ldt4ssc-geotwin")


def redact_text(text: str) -> str:
    text = re.sub(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", "[email-redacted]", text)
    text = re.sub(r"\+?\d[\d\s\-]{7,}\d", "[phone-redacted]", text)
    return text


def copy_redacted(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if src.suffix.lower() in {".md", ".txt", ".yaml", ".yml", ".json", ".jsonld"}:
        dest.write_text(redact_text(src.read_text(encoding="utf-8")), encoding="utf-8")
    else:
        shutil.copy2(src, dest)


def stage(rel_src: str, wp: str, sub: str, dest_name: str | None = None) -> None:
    src = ROOT / rel_src
    if not src.exists():
        print(f"skip missing {rel_src}")
        return
    name = dest_name or src.name
    dest = PACK / wp / sub / name
    copy_redacted(src, dest)
    print(f"staged {dest.relative_to(ROOT)}")


def main() -> None:
  # WP1
    stage("docs/platform/Validation.md", "WP1_Management", "01_Plans_and_Requirements")
    stage("TODO", "WP1_Management", "02_Working_Files", "GeoTwin_WP1_TODO_tracker_v01_2026-12-22.txt")
    if (LDT / "updates/2026-09-14-kick-off-meeting.md").exists():
        copy_redacted(
            LDT / "updates/2026-09-14-kick-off-meeting.md",
            PACK / "WP1_Management" / "01_Plans_and_Requirements" / "GeoTwin_WP1_kickoff_event_v01_2026-12-22.md",
        )

    # WP2
    stage("docs/Description.md", "WP2_Requirements_Architecture", "01_Plans_and_Requirements",
          "GeoTwin_WP2_Description_redacted_v01_2026-12-22.md")
    stage("docs/platform/Services.md", "WP2_Requirements_Architecture", "01_Plans_and_Requirements")
    stage("docs/References.md", "WP2_Requirements_Architecture", "02_Working_Files")
    for note in ("2026-10-08-codesign-workshop-nestos.md", "2026-10-14-codesign-workshop-sandanski.md"):
        p = LDT / "updates" / note
        if p.exists():
            copy_redacted(p, PACK / "WP2_Requirements_Architecture" / "01_Plans_and_Requirements" / f"GeoTwin_WP2_{note}")

    stage(
        "docs/Description.md",
        "WP2_Requirements_Architecture",
        "05_Approved_Outputs",
        "GeoTwin_WP2_PD3_external_pointer_v01_2026-12-22.md",
    )
    pointer = PACK / "WP2_Requirements_Architecture" / "05_Approved_Outputs" / "GeoTwin_WP2_PD3_external_pointer_v01_2026-12-22.md"
    if pointer.exists():
        pointer.write_text(
            "# PD3 — external submission\n\n"
            "Submitted PD3 is not stored in the GeoTwin-ELBG git repository.\n"
            "Public co-design updates reference `docs/pd3/` on the implementation repo;\n"
            "that folder is absent from this checkout.\n\n"
            "Retrieve the approved PD3 from consortium Nextcloud/GitLab.\n",
            encoding="utf-8",
        )

    # WP3
    wp3_docs = (
        ("docs/ingestion/README.md", "GeoTwin_WP3_ingestion_README_v01_2026-12-22.md"),
        ("docs/smart-data-models/README.md", "GeoTwin_WP3_smart_models_README_v01_2026-12-22.md"),
        ("docs/platform/Catalog.md", "Catalog.md"),
        ("docs/platform/LDES.md", "LDES.md"),
        ("docs/platform/Provenance.md", "Provenance.md"),
        ("docs/platform/Data-Modeller.md", "Data-Modeller.md"),
        ("docs/platform/Data-Sharing.md", "Data-Sharing.md"),
        ("docs/platform/EDC.md", "EDC.md"),
        ("storage/pipelines/README.md", "GeoTwin_WP3_pipelines_README_v01_2026-12-22.md"),
    )
    for rel, name in wp3_docs:
        stage(rel, "WP3_Data_Interoperability", "01_Plans_and_Requirements", name)
    stage(".env.example", "WP3_Data_Interoperability", "02_Working_Files",
          "GeoTwin_WP3_env_example_v01_2026-12-22")
    policies = ROOT / "catalog" / "policies"
    if policies.is_dir():
        dest_pol = PACK / "WP3_Data_Interoperability" / "02_Working_Files" / "odrl_policies"
        dest_pol.mkdir(parents=True, exist_ok=True)
        for f in policies.glob("*.jsonld"):
            copy_redacted(f, dest_pol / f.name)

    # WP4
    ml_docs = ROOT / "docs" / "ml"
    if ml_docs.is_dir():
        dest_ml = PACK / "WP4_AI_Models_Services" / "01_Plans_and_Requirements" / "ml"
        shutil.copytree(ml_docs, dest_ml, dirs_exist_ok=True)
        for f in dest_ml.rglob("*"):
            if f.is_file() and f.suffix.lower() in {".md", ".txt"}:
                f.write_text(redact_text(f.read_text(encoding="utf-8")), encoding="utf-8")
    stage("docs/marketplace/Listing.md", "WP4_AI_Models_Services", "01_Plans_and_Requirements")
    stage("catalog/datasets.yaml", "WP4_AI_Models_Services", "02_Working_Files",
          "GeoTwin_WP4_datasets_excerpt_v01_2026-12-22.yaml")
    kserve_readme = list((ROOT / "kserve").glob("*/README.md"))
    if kserve_readme:
        dest_k = PACK / "WP4_AI_Models_Services" / "02_Working_Files" / "kserve"
        dest_k.mkdir(parents=True, exist_ok=True)
        for f in kserve_readme:
            copy_redacted(f, dest_k / f"{f.parent.name}_README.md")

    # WP5
    um = ROOT / "docs" / "user-manuals"
    if um.is_dir():
        shutil.copytree(
            um,
            PACK / "WP5_Interfaces_Pilot" / "01_Plans_and_Requirements" / "user-manuals",
            dirs_exist_ok=True,
        )
        for f in (PACK / "WP5_Interfaces_Pilot" / "01_Plans_and_Requirements" / "user-manuals").rglob("*"):
            if f.is_file() and f.suffix.lower() == ".md":
                f.write_text(redact_text(f.read_text(encoding="utf-8")), encoding="utf-8")
    for doc in ("docs/platform/Map-Layers.md", "docker/GHCR.md", "dashboard/docs/accessibility-audit.md"):
        stage(doc, "WP5_Interfaces_Pilot", "01_Plans_and_Requirements")
    stage("dashboard/lib/dashboard-nav.ts", "WP5_Interfaces_Pilot", "02_Working_Files",
          "GeoTwin_WP5_dashboard_routes_v01_2026-12-22.ts")

    # WP6
    for doc in (
        "docs/platform/MIMs-Compliance.md",
        "docs/FOSS.txt",
        "docs/platform/Backup-Retention-DR.md",
        "docs/user-manuals/en/data-and-privacy.md",
        "docs/user-manuals/en/ai-transparency.md",
    ):
        stage(doc, "WP6_Dissemination_Compliance", "01_Plans_and_Requirements")
    stage("catalog/validate_legal_metadata.py", "WP6_Dissemination_Compliance", "02_Working_Files")

    approved = PACK / "WP1_Management" / "05_Approved_Outputs" / "GeoTwin_repository_link_v01_2026-12-22.md"
    approved.parent.mkdir(parents=True, exist_ok=True)
    approved.write_text(
        "# GeoTwin-ELBG implementation\n\n"
        "https://github.com/LioncodeYourITPeople/GeoTwin-ELBG\n\n"
        "Licence: EUPL-1.2\n",
        encoding="utf-8",
    )
    wp5_approved = PACK / "WP5_Interfaces_Pilot" / "05_Approved_Outputs" / approved.name
    wp5_approved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(approved, wp5_approved)

    updates_idx = PACK / "WP6_Dissemination_Compliance" / "05_Approved_Outputs" / "GeoTwin_LDT_public_updates_index_v01_2026-12-22.md"
    if LDT.is_dir():
        updates_idx.parent.mkdir(parents=True, exist_ok=True)
        lines = ["# ldt4ssc-geotwin updates (public record)\n"]
        for f in sorted((LDT / "updates").glob("2026-*.md")):
            lines.append(f"- {f.name}\n")
        updates_idx.write_text("".join(lines), encoding="utf-8")

    ci_list = PACK / "WP1_Management" / "02_Working_Files" / "GeoTwin_WP1_github_workflows_v01_2026-12-22.txt"
    wf = ROOT / ".github" / "workflows"
    if wf.is_dir():
        ci_list.write_text("\n".join(p.name for p in sorted(wf.glob("*.yml"))), encoding="utf-8")


if __name__ == "__main__":
    main()