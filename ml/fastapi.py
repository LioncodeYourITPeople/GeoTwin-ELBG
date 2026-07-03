"""FastAPI error mapping for ML operations."""

from fastapi import HTTPException, status

from ml.data.builder import DatasetBuildError
from ml.data.quality import QualityGateError
from ml.forest.train import TrainError
from ml.inference.errors import InferenceError, InsufficientDataError, ModelNotFoundError
from ml.ops.promotion import PromotionError
from ml.prediction.train import PredictionTrainError
from ml.whatif.errors import InvalidInterventionError, ScenarioNotFoundError, WhatIfError


def ml_http_exception(exc: Exception) -> HTTPException:
    if isinstance(exc, ModelNotFoundError):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"{exc} Run `make ml.train` to produce model artifacts.",
        )
    if isinstance(
        exc,
        (
            DatasetBuildError,
            QualityGateError,
            PredictionTrainError,
            TrainError,
            PromotionError,
            InferenceError,
            InsufficientDataError,
            WhatIfError,
            InvalidInterventionError,
            ScenarioNotFoundError,
        ),
    ):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    if isinstance(exc, FileNotFoundError):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        )
    if isinstance(exc, ValueError):
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail=f"ML operation failed: {exc}",
    )
