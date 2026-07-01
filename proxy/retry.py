import asyncio
import random
from typing import Callable, Any

async def with_retry(func: Callable, max_retries: int = 3, base_delay: float = 1.0) -> Any:
    """
    Exponential backoff with jitter.
    delay = base * 2^retry + jitter
    """
    for attempt in range(max_retries + 1):
        try:
            return await func()
        except Exception as e:
            if attempt == max_retries:
                raise e
            
            # Add jitter between 0 and 1 seconds
            jitter = random.random()
            delay = base_delay * (2 ** attempt) + jitter
            await asyncio.sleep(delay)
