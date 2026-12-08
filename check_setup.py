import os
import requests
from dotenv import load_dotenv
from google import genai

load_dotenv()

# GitHub check
r = requests.get(
    "https://api.github.com/rate_limit",
    headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    timeout=30,
)
r.raise_for_status()
print("GitHub OK, requests left:", r.json()["resources"]["core"]["remaining"])

# Gemini check
# Gemini check
import time
from google.genai import errors

client = genai.Client()

for attempt in range(4):
    try:
        reply = client.models.generate_content(
            model=os.environ["GEMINI_MODEL"],
            contents="Reply with only the word: ready",
        )
        print("Gemini OK:", reply.text)
        break
    except errors.ServerError as e:
        wait = 5 * 2 ** attempt  # 5, 10, 20, 40 seconds
        print(f"Gemini busy ({e.code}), retrying in {wait}s...")
        time.sleep(wait)
else:
    print("Gemini still unavailable. Try another model or wait.")