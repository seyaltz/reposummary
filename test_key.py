"""Simple Nebius API key check using SDK client."""

import os

from dotenv import load_dotenv
from openai import AuthenticationError, OpenAI


def main() -> None:
    load_dotenv()

    api_key = os.getenv("NEBIUS_API_KEY")
    if not api_key:
        print("Missing key. Set NEBIUS_API_KEY in .env")
        raise SystemExit(1)

    base_url = os.getenv("LLM_BASE_URL", "https://api.tokenfactory.nebius.com/v1/")
    model = os.getenv("LLM_MODEL", "deepseek-ai/DeepSeek-V3.2")

    client = OpenAI(api_key=api_key, base_url=base_url)

    print(f"Using model: {model}")
    print(f"Base URL: {base_url}")

    try:
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": "Reply with exactly: KEY_OK"}],
            temperature=0,
            max_tokens=8,
        )
        content = (resp.choices[0].message.content or "").strip()
        print(f"Model reply: {content}")
        print("Nebius key is valid.")
    except AuthenticationError:
        print("Nebius key is invalid (authentication failed).")
        raise SystemExit(2)
    except Exception as exc:
        print(f"Request failed: {exc}")
        raise SystemExit(3)


if __name__ == "__main__":
    main()
