"""Bias and fairness assessment for LabGeo M4.

Geographic subgroup performance, aggregate Eurostat demographic-context
slices, and vulnerable-facility coverage diagnostics.  Reports disparities
as coverage/quality metrics — **not** as protected-attribute discrimination
scores.
"""

from ml.fairness.config import FairnessConfig
from ml.fairness.orchestrator import FairnessReportResult, run_fairness_assessment

__all__ = ["FairnessConfig", "FairnessReportResult", "run_fairness_assessment"]
