import time
from typing import Dict, TypedDict

HOURLY_LIMIT = 10000

class BudgetInfo(TypedDict):
    used_tokens: int
    window_start: float

budgets: Dict[str, BudgetInfo] = {}

def check_and_deduct_budget(api_key: str, estimated_tokens: int) -> int:
    """
    Returns the remaining budget if successful.
    Raises ValueError if budget exceeded.
    """
    now = time.time()
    
    if api_key not in budgets:
        budgets[api_key] = {"used_tokens": 0, "window_start": now}
    
    # Reset if window expired (1 hour = 3600 seconds)
    if now - budgets[api_key]["window_start"] > 3600:
        budgets[api_key] = {"used_tokens": 0, "window_start": now}
        
    remaining = HOURLY_LIMIT - budgets[api_key]["used_tokens"]
    if estimated_tokens > remaining:
        raise ValueError(remaining)
        
    return remaining

def add_used_tokens(api_key: str, actual_tokens: int):
    now = time.time()
    if api_key not in budgets:
        budgets[api_key] = {"used_tokens": 0, "window_start": now}
    budgets[api_key]["used_tokens"] += actual_tokens

def get_budget_remaining() -> dict:
    now = time.time()
    res = {}
    for k, v in budgets.items():
        if now - v["window_start"] > 3600:
            res[k] = HOURLY_LIMIT
        else:
            res[k] = HOURLY_LIMIT - v["used_tokens"]
    return res
