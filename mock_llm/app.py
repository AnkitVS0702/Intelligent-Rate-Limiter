import asyncio
import random
import re
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional

from config import MOCK_MODE, MIN_LATENCY_MS, MAX_LATENCY_MS

app = FastAPI(title="Mock LLM Service")

class CompletionRequest(BaseModel):
    prompt: str
    max_tokens: Optional[int] = 200

def count_tokens(prompt: str) -> int:
    pieces = re.findall(r"\w+|[^\w\s]", prompt)
    return len(pieces)

@app.post("/v1/completions")
async def completions(req: CompletionRequest):
    # Support down mode before latency
    if MOCK_MODE == "down":
        # Simulate unreachability/timeout
        await asyncio.sleep(35)
        raise HTTPException(status_code=503, detail="Service Unavailable")

    # Determine mode per request if random
    mode = MOCK_MODE
    if mode == "random":
        mode = random.choice(["normal", "slow", "flaky", "always_429", "always_500"])

    # Determine delay
    if mode == "slow":
        await asyncio.sleep(2.0)
    elif mode == "normal" or mode == "flaky":
        # Add random latency 200-800 ms per request as instructed in random mode, 
        # or just generally for realism.
        latency = random.randint(MIN_LATENCY_MS, MAX_LATENCY_MS) / 1000.0
        await asyncio.sleep(latency)

    # Handle flaky
    if mode == "flaky":
        if random.random() < 0.3:
            return JSONResponse(status_code=500, content={"error": "Flaky Error"})

    # Handle fixed errors
    if mode == "always_429":
        return JSONResponse(status_code=429, content={"error": "Too Many Requests"})
    if mode == "always_500":
        return JSONResponse(status_code=500, content={"error": "Internal Server Error"})

    # Normal success
    actual_tokens = count_tokens(req.prompt)
    
    first_part = req.prompt[:20] if len(req.prompt) > 20 else req.prompt
    response_text = f"Mock response for: {first_part}"
    completion_tokens = count_tokens(response_text)
    
    return {
        "text": response_text,
        "usage": {
            "prompt_tokens": actual_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": actual_tokens + completion_tokens
        }
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8001, reload=True)
