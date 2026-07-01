import asyncio
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from config import MOCK_LLM_URL, PROXY_PORT
from tokenizer import estimate_tokens
from budget import check_and_deduct_budget, add_used_tokens, get_budget_remaining
from cache import get_best_cached_response, add_to_cache
from retry import with_retry

app = FastAPI(title="LLM Proxy")

class ChatRequest(BaseModel):
    api_key: str
    prompt: str

class ChatResponse(BaseModel):
    text: str
    cached: bool = False
    degraded: bool = False
    estimated_tokens: int = 0
    actual_tokens: Optional[int] = None
    similarity_score: Optional[float] = None

# Metrics tracking
metrics_store = {
    "total_requests": 0,
    "cache_hits": 0,
    "tokens_saved": 0,
    "degraded_responses": 0,
    "total_estimation_error_pct": 0.0,
    "requests_with_actual_tokens": 0,
}

@app.post("/v1/chat", response_model=ChatResponse)
async def chat(req: ChatRequest):
    metrics_store["total_requests"] += 1
    
    # 1. Semantic Cache Check
    cached_text, sim_score = get_best_cached_response(req.api_key, req.prompt)
    if sim_score > 0.80 and cached_text:
        metrics_store["cache_hits"] += 1
        metrics_store["tokens_saved"] += estimate_tokens(req.prompt)
        return ChatResponse(
            text=cached_text,
            cached=True,
            degraded=False,
            similarity_score=sim_score
        )
    
    # 2. Token Estimation & Budget Check
    estimated_tokens = estimate_tokens(req.prompt)
    try:
        remaining = check_and_deduct_budget(req.api_key, estimated_tokens)
    except ValueError as e:
        return JSONResponse(
            status_code=429, 
            content={"error": "Token budget exceeded", "remaining_budget": int(str(e))}
        )
    
    # 3. Call Mock LLM with Retry
    async def call_mock_llm():
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{MOCK_LLM_URL}/v1/completions",
                json={"prompt": req.prompt, "max_tokens": 200},
                timeout=10.0
            )
            if resp.status_code in [429, 500, 502, 503, 504]:
                resp.raise_for_status()
            return resp.json()

    try:
        data = await asyncio.wait_for(with_retry(call_mock_llm, max_retries=3), timeout=30.0)
        
        actual_tokens = data.get("usage", {}).get("total_tokens", 0)
        response_text = data.get("text", "")
        
        # Update budget & Cache
        add_used_tokens(req.api_key, actual_tokens)
        add_to_cache(req.api_key, req.prompt, response_text)
        
        if actual_tokens > 0:
            error_pct = abs(estimated_tokens - actual_tokens) / actual_tokens
            metrics_store["total_estimation_error_pct"] += error_pct
            metrics_store["requests_with_actual_tokens"] += 1
        
        return ChatResponse(
            text=response_text,
            cached=False,
            degraded=False,
            estimated_tokens=estimated_tokens,
            actual_tokens=actual_tokens
        )
        
    except (asyncio.TimeoutError, Exception):
        # 4. Graceful Degradation
        if sim_score > 0.50 and cached_text:
            metrics_store["degraded_responses"] += 1
            metrics_store["cache_hits"] += 1
            metrics_store["tokens_saved"] += estimate_tokens(req.prompt)
            return ChatResponse(
                text=cached_text,
                cached=True,
                degraded=True,
                similarity_score=sim_score
            )
        else:
            raise HTTPException(status_code=503, detail="Service Unavailable and no suitable cache available")

@app.get("/v1/metrics")
async def get_metrics():
    req_count = metrics_store["requests_with_actual_tokens"]
    avg_err = (metrics_store["total_estimation_error_pct"] / req_count) if req_count > 0 else 0.0
    total = metrics_store["total_requests"]
    hit_rate = (metrics_store["cache_hits"] / total) if total > 0 else 0.0
    
    return {
        "cache_hit_rate": hit_rate,
        "total_requests": total,
        "tokens_saved": metrics_store["tokens_saved"],
        "degraded_responses": metrics_store["degraded_responses"],
        "avg_estimation_error_pct": avg_err,
        "budget_remaining": get_budget_remaining()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=PROXY_PORT, reload=True)
