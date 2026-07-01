# LLM Proxy Service

This project implements an intelligent, cost-saving API Proxy that sits between clients and an upstream LLM provider (simulated by a Mock LLM Service). The proxy handles token-aware rate limiting, semantic deduplication (caching), and graceful degradation during upstream outages.

## Features

1. **Token-Aware Rate Limiting (Budgeting)**
   - Each API key has a budget of 10,000 tokens per hour.
   - The proxy uses a fast, heuristic regex-based tokenizer to estimate the token count of incoming prompts.
   - If an incoming request is estimated to push an API key over its remaining budget, it is rejected with a `429 Too Many Requests` error.

2. **Semantic Dedup Cache**
   - Implements a basic, dependency-free TF-IDF and Cosine Similarity engine from scratch using standard Python modules.
   - Caches responses for 5 minutes per API key.
   - If a new prompt has a cosine similarity of > 0.80 to a previously cached prompt, the proxy returns the cached response immediately, bypassing the upstream LLM and saving on token costs.

3. **Graceful Degradation & Resilience**
   - **Retries:** Implements an exponential backoff with jitter retry mechanism for upstream errors (e.g., connection timeouts, 429s, 500s). Max 3 retries.
   - **Degradation:** If the upstream LLM is completely unreachable or times out (enforced 30-second threshold), the proxy searches the cache for a "good enough" response (cosine similarity > 0.50). If found, it returns it with a `degraded=true` flag instead of failing completely.

4. **Metrics**
   - The proxy exposes a `/v1/metrics` endpoint that tracks `cache_hit_rate`, `total_requests`, `tokens_saved`, `degraded_responses`, average token estimation error, and the remaining budget per API key.

## Project Structure

```text
Rate Limiter/
│
├── proxy/
│   ├── app.py         # Main proxy API using FastAPI (Port 8000)
│   ├── config.py      # Configuration for proxy
│   ├── budget.py      # Rate limiting and budget tracking logic
│   ├── cache.py       # In-memory dictionary cache manager
│   ├── similarity.py  # Manual TF-IDF and Cosine Similarity math
│   └── retry.py       # Exponential backoff with jitter
│
├── mock_llm/
│   ├── app.py         # Simulated upstream LLM API (Port 8001)
│   └── config.py      # Configuration for Mock LLM (latency, error modes)
│
├── test.py            # Automated manual verification script
├── requirements.txt   # Python dependencies
└── README.md
```

## Prerequisites

- Python 3.8+
- The project relies only on standard, lightweight libraries: `fastapi`, `uvicorn`, `httpx`, and `pydantic`. It does not require heavy NLP libraries or databases.

### Installation

1. Clone or download the project folder.
2. Open your terminal in the root folder (`Rate Limiter`).
3. Install the required dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## How to Run

You need to run two separate services: the **Mock LLM** and the **Proxy**.

### 1. Start the Mock LLM Service
Open a new terminal window/tab:
```bash
cd mock_llm
python app.py
```
*The Mock LLM will start on `http://localhost:8001`.*

### 2. Start the Proxy Service
Open another terminal window/tab:
```bash
cd proxy
python app.py
```
*The Proxy will start on `http://localhost:8000`.*

---

## How to Test

You can test the project's features manually using `curl` or automatically using the provided `test.py` script.

### Automated Testing

Open a third terminal window in the root directory and run:
```bash
python test.py
```
This script will sequentially:
1. Make a normal request.
2. Make an identical request (to trigger a `cached: true` response).
3. Make a semantically similar request (e.g. changing punctuation/casing) to trigger the semantic cache.
4. Fetch and display the metrics from `/v1/metrics`.

### Manual Testing with cURL

**1. Normal Chat Request**
```bash
curl -X POST http://localhost:8000/v1/chat \
     -H "Content-Type: application/json" \
     -d '{"api_key": "my_test_key", "prompt": "What is the capital of France?"}'
```

**2. Check Metrics**
```bash
curl http://localhost:8000/v1/metrics
```

### Testing Failure Modes (Graceful Degradation)

The Mock LLM supports different deterministic failure modes. You can trigger them by setting the `MOCK_MODE` environment variable before starting `mock_llm/app.py`.

Available modes: `normal`, `slow`, `flaky`, `always_429`, `always_500`, `down`, `random`.

To test **Graceful Degradation**:
1. Make a normal request through the proxy so a response gets cached.
2. Stop the `mock_llm` server.
3. Restart it with the `down` mode (simulates an unresponsive server):
   ```bash
   # On Windows (Command Prompt):
   set MOCK_MODE=down
   python app.py
   
   # On Windows (PowerShell):
   $env:MOCK_MODE="down"
   python app.py
   ```
4. Send a slightly varied prompt through the proxy.
5. The proxy will attempt to retry, hit the 30-second timeout, gracefully degrade, and return the cached response with `degraded=True` (provided the similarity is > 0.50).
