# LLM Proxy Assignment -- 5 Phase Implementation Plan

## Overall Architecture

``` text
Client
   |
POST /v1/chat
   |
+------------------+
|    Proxy API     |
+------------------+
 |   |        |
 |   |        +--> Semantic Cache
 |   +-----------> Token Budget Manager
 +---------------> Retry/Degradation
                  |
             Mock LLM API
```

The proxy contains all business logic. The Mock LLM is intentionally
simple.

------------------------------------------------------------------------

# Phase 1 -- Build the Mock LLM Service

**Goal:** Create the fake LLM that the proxy will call.

## Project

``` text
mock_llm/
    app.py
```

Runs on **localhost:8001**

## Endpoint

`POST /v1/completions`

Input

``` json
{
  "prompt":"...",
  "max_tokens":200
}
```

### Token Counter

Do **not** use tokenizer libraries.

Use a regex such as:

``` python
re.findall(r"\w+|[^\w\s]", prompt)
```

Count all non-empty pieces as the **actual token count**.

### Response

Generate a dummy response:

``` text
Mock response for: <first part of prompt>
```

Return

``` json
{
  "text":"...",
  "usage":{
    "prompt_tokens":0,
    "completion_tokens":0,
    "total_tokens":0
  }
}
```

### Failure Modes

Support:

-   normal
-   slow
-   flaky
-   always_429
-   always_500
-   down

Add random latency between **200--800 ms**.

------------------------------------------------------------------------

# Phase 2 -- Build the Basic Proxy

Create another FastAPI app.

``` text
proxy/
    app.py
```

Runs on **localhost:8000**

## Endpoint

`POST /v1/chat`

For now:

1.  Receive request
2.  Forward to Mock LLM
3.  Return response

Use `httpx` or `requests`.

Also implement:

`GET /v1/metrics`

Initially return only:

``` json
{
  "total_requests":0
}
```

------------------------------------------------------------------------

# Phase 3 -- Token Budget + Token Estimation

Implement Capability #1.

## Budget Manager

Maintain:

``` python
budgets = {
    api_key:{
        "used_tokens":0,
        "window_start":timestamp
    }
}
```

Every request:

-   Reset after one hour
-   Compute remaining budget
-   Reject if estimated tokens exceed remaining budget

Return HTTP **429** with remaining budget.

## Token Estimation

Create a heuristic that counts:

-   English words
-   Numbers
-   Punctuation
-   Python symbols
-   JSON symbols

Goal:

-   English prose
-   Python code
-   JSON
-   Mixed text

After the LLM responds:

-   Read actual token count
-   Compute estimation error
-   Store cumulative error

Metric:

    Average Error %
    = Sum(error %) / Number of requests

------------------------------------------------------------------------

# Phase 4 -- Semantic Dedup Cache

Implement Capability #2.

## Cache Structure

``` python
cache = {
    api_key:[
        {
            "prompt":"",
            "response":"",
            "timestamp":0,
            "tfidf":{}
        }
    ]
}
```

### Cache Rules

-   Cache is isolated per API key
-   Expire entries after 5 minutes
-   Cache hits must NOT call Mock LLM
-   Cache hits must NOT consume token budget

### TF-IDF

Implement manually.

#### TF

    TF = word_count / total_words

#### IDF

    IDF = log(N / DF)

where

-   N = cached prompts
-   DF = prompts containing the word

#### TF-IDF Vector

    weight = TF × IDF

### Cosine Similarity

Implement manually using:

-   dictionaries
-   math.sqrt()

Formula

    dot_product / (normA × normB)

Search every cached prompt.

If similarity \> **0.80**

-   return cached response
-   cached=true

Otherwise

-   call LLM
-   store response in cache

------------------------------------------------------------------------

# Phase 5 -- Graceful Degradation + Metrics

Implement Capability #3.

## Retry Logic

Retry on:

-   timeout
-   connection error
-   HTTP 429
-   HTTP 500

Use:

    delay = base × 2^retry + jitter

Maximum:

-   3 retries

## Graceful Degradation

If retries fail beyond configurable threshold (default **30 seconds**):

Search cache.

If best similarity \> **0.50**

Return

-   cached response
-   degraded=true

Otherwise

Return HTTP **503**

Recovery happens automatically when the Mock LLM becomes healthy.

## Metrics

Maintain:

-   total_requests
-   cache_hits
-   tokens_saved
-   degraded_responses
-   total_estimation_error
-   budget_remaining per API key

Compute:

    cache_hit_rate = cache_hits / total_requests

Expose through:

`GET /v1/metrics`

------------------------------------------------------------------------

# Suggested Project Structure

``` text
project/
│
├── proxy/
│   ├── app.py
│   ├── config.py
│   ├── budget.py
│   ├── cache.py
│   ├── similarity.py
│   ├── tokenizer.py
│   ├── retry.py
│   ├── metrics.py
│   └── models.py
│
├── mock_llm/
│   ├── app.py
│   └── config.py
│
├── requirements.txt
└── README.md
```

## Responsibilities

-   **config.py** -- constants and environment variables
-   **tokenizer.py** -- heuristic token estimator
-   **budget.py** -- hourly budget management
-   **cache.py** -- cache storage and expiration
-   **similarity.py** -- TF-IDF and cosine similarity
-   **retry.py** -- exponential backoff with jitter
-   **metrics.py** -- statistics
-   **app.py** -- API routes and orchestration

------------------------------------------------------------------------

# Recommended Development Order

1.  Mock LLM
2.  Basic Proxy
3.  Token Budget + Estimation
4.  Semantic Cache
5.  Graceful Degradation + Metrics

Each phase produces a working system before adding the next capability,
making testing and debugging straightforward.
