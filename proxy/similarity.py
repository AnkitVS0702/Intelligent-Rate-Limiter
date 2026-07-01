import math
import re
from typing import List, Dict

def tokenize(text: str) -> List[str]:
    # Simple word tokenization for tfidf
    return re.findall(r"\w+", text.lower())

def compute_tf(words: List[str]) -> Dict[str, float]:
    tf = {}
    total = len(words)
    if total == 0:
        return tf
    for w in words:
        tf[w] = tf.get(w, 0.0) + 1.0
    for w in tf:
        tf[w] = tf[w] / total
    return tf

def compute_idf(docs: List[List[str]]) -> Dict[str, float]:
    N = len(docs)
    df = {}
    for doc in docs:
        unique_words = set(doc)
        for w in unique_words:
            df[w] = df.get(w, 0.0) + 1.0
            
    idf = {}
    for w, count in df.items():
        # Add 1.0 smoothing so terms appearing in all docs don't get 0 weight
        idf[w] = math.log(N / count) + 1.0
    return idf

def compute_tfidf_vector(tf: Dict[str, float], idf: Dict[str, float]) -> Dict[str, float]:
    vec = {}
    for w, tf_val in tf.items():
        if w in idf:
            vec[w] = tf_val * idf[w]
    return vec

def cosine_similarity(vec1: Dict[str, float], vec2: Dict[str, float]) -> float:
    dot_product = sum(vec1.get(w, 0.0) * vec2.get(w, 0.0) for w in set(vec1) | set(vec2))
    
    norm1 = math.sqrt(sum(v * v for v in vec1.values()))
    norm2 = math.sqrt(sum(v * v for v in vec2.values()))
    
    if norm1 == 0.0 or norm2 == 0.0:
        return 0.0
        
    return dot_product / (norm1 * norm2)
