from typing import Any, Dict, Optional
from fastapi import APIRouter, Query
from llm.model_registry import MODEL_REGISTRY, enabled_models, models_for_capability
from llm.task_model_selector import PROFILES, model_taxonomy, recommend_engine
from finai_intelligence.amio import AMIO

router = APIRouter(prefix="/api/v1/models", tags=["models"])

@router.get("")
def models(capability: Optional[str] = Query(default=None)) -> Dict[str, Any]:
    specs = models_for_capability(capability) if capability else list(MODEL_REGISTRY.values())
    enabled = {spec.model_id for spec in enabled_models()}
    return {
        "models": [
            {
                "model_id": spec.model_id,
                "model_name": spec.model_name,
                "role": spec.role,
                "capabilities": list(spec.capabilities),
                "enabled": spec.model_id in enabled,
                "configuration_note": (
                    "Registry-enabled; provider credentials and runtime readiness are not verified."
                    if spec.model_id in enabled else
                    "Registered but disabled in the model registry."
                ),
            }
            for spec in specs
        ],
    }

@router.get("/recommendation")
def model_recommendation(
    task: str = Query(..., min_length=1, max_length=32),
    profile: str = Query(default="recommended", min_length=1, max_length=24),
) -> Dict[str, Any]:
    """Explain the keyless-first engine choice; never probes or bills a provider."""
    try:
        return recommend_engine(task, profile, hosted_inference_available=False)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/amio/route")
def amio_route(
    task: str = Query(..., min_length=2, max_length=40),
    profile: str = Query(default="RECOMMENDED", min_length=3, max_length=16),
) -> Dict[str, Any]:
    """Return AMIO routing policy without invoking or probing any provider."""
    try:
        return AMIO().route(task, profile)
    except ValueError as exc:
        from fastapi import HTTPException
        raise HTTPException(status_code=422, detail=str(exc)) from None


@router.get("/profiles")
def model_profiles() -> Dict[str, Any]:
    return {
        "default": "recommended",
        "profiles": [{"id": key, "label": label} for key, label in PROFILES.items()],
        "note": "Profile selection changes recommendation policy only; it does not install weights or imply hosted capacity.",
    }


@router.get("/taxonomy")
def model_taxonomy_catalog() -> Dict[str, Any]:
    """Expose all requested model families without implying they are installed."""
    return model_taxonomy()
