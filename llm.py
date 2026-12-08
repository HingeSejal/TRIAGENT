import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()
client = genai.Client()


def ask_json(system, prompt, schema):
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        response_schema=schema,
    )
    for attempt in range(4):
        try:
            reply = client.models.generate_content(
                model=os.environ["GEMINI_MODEL"], contents=prompt, config=config
            )
            break
        except errors.APIError as e:
            if e.code not in (429, 500, 503) or attempt == 3:
                raise
            wait = 5 * 2 ** attempt
            print(f"Gemini busy ({e.code}), retrying in {wait}s...")
            time.sleep(wait)

    if reply.parsed is None:
        raise ValueError("Gemini did not return the expected JSON")
    return reply.parsed