import re

def estimate_tokens(text: str) -> int:
    # A basic heuristic: just split by whitespace and punctuation.
    # We use a regex that matches sequences of word characters or individual non-word characters.
    pieces = re.findall(r"\w+|[^\w\s]", text)
    return len(pieces)
