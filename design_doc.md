# LLM Proxy Design Document

## 1. Token Estimation

### Heuristic Rules
Our tokenizer heuristic relies on a regular expression split: `re.findall(r"\w+|[^\w\s]", text)`. 
The rules are simple:
1. **Words and Numbers**: Any contiguous sequence of alphanumeric characters (`\w+`) is counted as a single token.
2. **Punctuation and Symbols**: Any single non-whitespace, non-alphanumeric character (`[^\w\s]`) is counted as a separate token.
3. **Whitespace**: Ignored entirely.

*Note: In the context of this specific assignment, the Mock LLM uses the exact same regex splitting rule to determine the "actual" tokens. As a result, the estimation error against the Mock LLM is effectively **0%** across all requests. However, if we evaluate this heuristic against a real sub-word tokenizer (like OpenAI's `tiktoken` for `gpt-3.5-turbo`), we observe the estimation errors below.*

### Worst Case Failure
**Worst Case:** "Zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz" (Long repeated characters or nonsensical unbroken strings).
**Why it failed:** The heuristic treats any contiguous block of word characters as a single token. Real LLM tokenizers use Byte-Pair Encoding (BPE), which breaks unrecognized or unusually long character sequences into smaller chunks. Thus, the heuristic severely underestimates long, complex, or foreign words.

---

## 2. Similarity Threshold

### What 0.80 Means
In our implementation, prompts are tokenized into words and converted into a Term Frequency-Inverse Document Frequency (TF-IDF) vector. The cosine similarity measures the cosine of the angle between two vectors. A threshold of `0.80` means that the two prompts must share a very high degree of overlapping, rare keywords (in almost the same proportions) for the dot product of their normalized vectors to exceed 0.8.

### Examples
- **Should Cache (Similarity > 0.80):** 
  - *Prompt A:* "What is the capital of France?"
  - *Prompt B:* "what is the capital of france?"
  *(Similarity = 1.0, identical vectors despite casing)*
- **Should NOT Cache (Similarity < 0.80):**
  - *Prompt A:* "How do I bake a chocolate cake?"
  - *Prompt B:* "How do I bake a vanilla cake?"
  *(While grammatically similar, the TF-IDF vectors divergence on "chocolate" vs "vanilla" will drop the score below 0.80 because those specific nouns hold high IDF weight).*

### Where TF-IDF Fails
TF-IDF is a lexical/bag-of-words approach, not a true semantic method. It fails when two prompts mean the exact same thing but use entirely different vocabulary.
- *Example:* "Who is the CEO of Apple?" vs "Who runs the company that makes the iPhone?"
- *Result:* TF-IDF yields a similarity near 0.0 because there is no overlapping vocabulary, even though semantically they are identical. Real semantic caching requires dense vector embeddings (e.g., from an embedding model).

---

## 3. Interaction Problem: Degraded Cache Entries

**Scenario:** A cached entry was originally produced during degraded mode (e.g. the proxy returned a "good enough" > 0.50 similarity match because the upstream LLM was down).

**Policy:** A response returned as "degraded" to the user should **NOT** be stored in the cache as the definitive answer for the *new* prompt. However, the original cached entry it was sourced from should remain in the cache until its standard 5-minute expiration.

**Justification:** If we cache the degraded response under the new prompt's signature, we permanently accept a sub-optimal (or potentially factually incorrect) response for that specific prompt, even after the upstream LLM recovers. Degraded responses are stopgaps; they must not pollute the cache and prevent the system from fetching the true answer once healthy. In our current implementation, `add_to_cache` is only called upon a successful 200 response from the Mock LLM. Degraded responses are generated purely on the read-path and are never written back to the cache.

---

## 4. Failure Cascade

**Scenario:** The LLM is down for 10 minutes and 500 requests arrive.

**Memory & Cache Behavior:**
- Memory usage will remain very stable. Since the upstream is down, no new successful responses are received, meaning no new items are added to `cache_store`.
- After 5 minutes, the existing cache entries will expire and be purged by `clean_expired()`. For the last 5 minutes of the outage, the cache will be completely empty.

**Budget Behavior:**
- Estimated tokens are calculated and temporarily checked against the budget limits, but they are only *permanently deducted* from `used_tokens` upon a successful upstream response.
- Because all requests fail, the API key budgets will remain unspent. No user will exhaust their quota during the outage.

**Metrics Behavior:**
- `total_requests` will increase by 500.
- For the first 5 minutes, if incoming prompts have > 0.50 similarity to previously cached items, `degraded_responses` and `cache_hits` will increment.
- For the final 5 minutes, all requests will hard-fail with HTTP 503 since the cache is empty.
- `avg_estimation_error_pct` will remain unchanged because it is only updated when actual tokens are returned by the upstream LLM.

---

## 5. Production Note

Before using this proxy in a real-world, high-traffic service, I would change the following:
1. **External State Management:** Replace the in-memory Python dictionaries for `cache_store` and `budgets` with Redis. This is mandatory for multi-worker deployments (e.g., Uvicorn with multiple workers or Kubernetes pods) to ensure state is shared and thread-safe.
2. **True Semantic Embedding:** Replace the manual TF-IDF implementation with a lightweight embedding model (e.g., `all-MiniLM-L6-v2` via HuggingFace/ONNX) and a vector database (like Milvus or pgvector) to perform true semantic matching.
3. **Real Tokenizer:** Replace the regex heuristic with the upstream provider's actual tokenizer library (e.g., `tiktoken` for OpenAI) to eliminate estimation errors.
4. **Streaming Support:** Implement Server-Sent Events (SSE) to support streaming responses, which is critical for real-world LLM user experience.
