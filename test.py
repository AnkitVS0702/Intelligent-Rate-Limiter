import httpx

def run_tests():
    print("Testing LLM Proxy...")
    
    with httpx.Client() as client:
        # 1. Normal request
        print("\n--- Test 1: Normal Request ---")
        try:
            resp = client.post("http://localhost:8000/v1/chat", json={
                "api_key": "test_key",
                "prompt": "Hello world, what is the meaning of life?"
            })
            print(f"Status: {resp.status_code}")
            print(resp.json())
        except Exception as e:
            print("Failed:", e)
            
        # 2. Cache hit request (identical)
        print("\n--- Test 2: Cache Hit (Identical) ---")
        try:
            resp = client.post("http://localhost:8000/v1/chat", json={
                "api_key": "test_key",
                "prompt": "Hello world, what is the meaning of life?"
            })
            print(f"Status: {resp.status_code}")
            print(resp.json())
        except Exception as e:
            print("Failed:", e)
            
        # 3. Cache hit request (similar > 0.80)
        print("\n--- Test 3: Cache Hit (Similar) ---")
        try:
            resp = client.post("http://localhost:8000/v1/chat", json={
                "api_key": "test_key",
                "prompt": "Hello world! what is the true meaning of life?"
            })
            print(f"Status: {resp.status_code}")
            print(resp.json())
        except Exception as e:
            print("Failed:", e)

        # 4. Metrics Check
        print("\n--- Test 4: Metrics ---")
        try:
            resp = client.get("http://localhost:8000/v1/metrics")
            print(f"Status: {resp.status_code}")
            print(resp.json())
        except Exception as e:
            print("Failed:", e)

if __name__ == "__main__":
    run_tests()
