"""EU AI Act limited-risk transparency endpoints."""

from fastapi import APIRouter

from ml.governance.proposals import DISCLAIMER_EL, DISCLAIMER_EN, build_transparency

from app.schemas.compliance import AiNoticeResponse

router = APIRouter(prefix="/compliance", tags=["compliance"])


@router.get("/ai-notice", response_model=AiNoticeResponse)
async def get_ai_notice() -> AiNoticeResponse:
    payload = build_transparency(
        shap_available=True,
        shap_method="SHAP TreeExplainer (RF) / GradientExplainer (LSTM)",
    )
    return AiNoticeResponse(
        processing_purpose=payload["processing_purpose"],
        human_oversight_url=payload["human_oversight_url"],
        shap_available=payload["explainability"]["shap_available"],
        disclaimer_en=payload["disclaimer"],
        disclaimer_el=payload["disclaimer_el"],
    )
