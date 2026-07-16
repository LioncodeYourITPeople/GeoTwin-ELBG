"""EU AI Act transparency notice metadata."""

from pydantic import BaseModel, Field


class AiNoticeResponse(BaseModel):
    risk_classification: str = "limited_risk"
    regulation_refs: list[str] = Field(default_factory=lambda: ["eu-ai-act"])
    ai_system_role: str = "advisory"
    processing_purpose: str
    human_oversight_url: str
    shap_available: bool = False
    disclaimer_en: str
    disclaimer_el: str
    help_manual_path: str = "/help/ai-transparency"
