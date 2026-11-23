
import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")

if not api_key:
    raise RuntimeError("Gemini API key not found")

client = genai.Client(
    api_key=api_key,
    http_options=types.HttpOptions(timeout=15000),
)

models = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-2.5-flash",
]

try:
    for model in models:
        print(f"\nTesting: {model}")
        start = time.perf_counter()

        try:
            response = client.models.generate_content(
                model=model,
                contents="Reply with exactly: AgentOps ready",
            )

            latency = time.perf_counter() - start

            print("Status: SUCCESS")
            print("Response:", response.text)
            print(f"Latency: {latency:.2f} seconds")

            usage = response.usage_metadata
            if usage:
                print("Input tokens:", usage.prompt_token_count)
                print("Output tokens:", usage.candidates_token_count)

        except Exception as exc:
            print("Status: FAILED")
            print("Error:", type(exc).__name__, str(exc)[:300])

        time.sleep(3)
finally:
    client.close()
