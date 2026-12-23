from __future__ import annotations

import base64
import json
import re

import httpx

from app.config import settings
from app.schemas import VisionAnalysis


VISION_PROMPT = """You are assisting with accessibility barrier reporting. Inspect the supplied image and return JSON only with this exact structure:
{
  "hazard_detected": boolean,
  "hazard_type": "blocked_path|stairs|broken_ramp|steep_slope|poor_surface|poor_lighting|missing_tactile_paving|elevator_outage|other|unclear",
  "confidence": number,
  "description": string,
  "visible_accessibility_features": [string],
  "limitations": [string]
}
Only describe what is visibly supported by the image. Do not infer exact location, slope, legal compliance, or whether a route is safe. If the image is ambiguous, set hazard_type to "unclear" and confidence low. This is a tentative aid for a human reviewer, not a safety certification."""


async def analyze_accessibility_image(image_bytes: bytes, mime_type: str) -> dict:
    if not settings.gemini_api_key:
        raise RuntimeError("AI image analysis is not configured. Set GEMINI_API_KEY in the root .env file.")

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    payload = {
        "contents": [{
            "role": "user",
            "parts": [
                {"text": VISION_PROMPT},
                {"inlineData": {"mimeType": mime_type, "data": base64.b64encode(image_bytes).decode("ascii")}},
            ],
        }],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    async with httpx.AsyncClient(timeout=45.0) as client:
        response = await client.post(
            url,
            headers={"x-goog-api-key": settings.gemini_api_key},
            json=payload,
        )
        response.raise_for_status()
        body = response.json()

    try:
        text = body["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ValueError("The vision provider returned an unexpected response") from exc

    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.IGNORECASE)
    result = json.loads(text)
    validated = VisionAnalysis.model_validate({
        **result,
        "status": "ai_assisted_unverified",
        "review_notice": "Review this suggestion. AI output is not proof of a barrier or route safety.",
    })
    return validated.model_dump()
