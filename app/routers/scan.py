"""M5 — Multimodal safety scan."""

from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from app.schemas import ScanResponse
from app.services.scan_svc import analyze_image

router = APIRouter(prefix="/api/scan", tags=["scan"])


@router.post("", response_model=ScanResponse)
async def safety_scan(file: UploadFile = File(...)) -> ScanResponse:
    data = await file.read()
    result = await analyze_image(data, file.content_type or "", file.filename)
    if "error" in result:
        code = 400
        if result["error"] == "too_large":
            code = 413
        raise HTTPException(status_code=code, detail=result["detail"])
    return ScanResponse(**result)
