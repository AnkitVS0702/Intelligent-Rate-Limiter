import time
from typing import List, Dict, Optional, Tuple

from similarity import tokenize, compute_tf, compute_idf, compute_tfidf_vector, cosine_similarity

# Cache Structure: { api_key: [ { "prompt": str, "response": str, "timestamp": float, "tokens": List[str] } ] }
cache_store: Dict[str, List[dict]] = {}

def clean_expired(api_key: str):
    now = time.time()
    if api_key in cache_store:
        cache_store[api_key] = [
            entry for entry in cache_store[api_key] 
            if now - entry["timestamp"] <= 300 # 5 minutes
        ]

def get_best_cached_response(api_key: str, new_prompt: str) -> Tuple[Optional[str], float]:
    clean_expired(api_key)
    
    if api_key not in cache_store or len(cache_store[api_key]) == 0:
        return None, 0.0
        
    entries = cache_store[api_key]
    docs = [entry["tokens"] for entry in entries]
    new_tokens = tokenize(new_prompt)
    docs.append(new_tokens)
    
    idf = compute_idf(docs)
    
    new_tf = compute_tf(new_tokens)
    new_vec = compute_tfidf_vector(new_tf, idf)
    
    best_sim = 0.0
    best_response = None
    
    for entry in entries:
        tf = compute_tf(entry["tokens"])
        vec = compute_tfidf_vector(tf, idf)
        
        sim = cosine_similarity(new_vec, vec)
        if sim > best_sim:
            best_sim = sim
            best_response = entry["response"]
            
    return best_response, best_sim

def add_to_cache(api_key: str, prompt: str, response: str):
    clean_expired(api_key)
    if api_key not in cache_store:
        cache_store[api_key] = []
        
    cache_store[api_key].append({
        "prompt": prompt,
        "response": response,
        "timestamp": time.time(),
        "tokens": tokenize(prompt)
    })
