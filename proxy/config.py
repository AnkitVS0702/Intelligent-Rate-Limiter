import os

MOCK_LLM_URL = os.getenv("MOCK_LLM_URL", "http://localhost:8001")
PROXY_PORT = int(os.getenv("PROXY_PORT", "8000"))
