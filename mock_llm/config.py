import os

# Failure mode can be: normal, slow, flaky, always_429, always_500, down, random
MOCK_MODE = os.getenv("MOCK_MODE", "normal")
MIN_LATENCY_MS = int(os.getenv("MIN_LATENCY_MS", "200"))
MAX_LATENCY_MS = int(os.getenv("MAX_LATENCY_MS", "800"))
