from db.base import Base

from db.models.ml_inference import MlInferenceRun
from db.models.ngsi_history import NgsiObservationHistory

__all__ = ["Base", "MlInferenceRun", "NgsiObservationHistory"]
