from pydantic import BaseModel

from ai_features.llm.client import get_llm_client


class Capital(BaseModel):
    country: str
    capital: str


def main() -> None:
    client = get_llm_client()

    reply = client.generate(
        [{"role": "user", "content": "Reply with the single word: pong"}]
    )
    print("generate           ->", reply.text.strip())
    print("  model:", reply.model)
    print("  usage:", reply.usage, "| latency:", f"{reply.latency_s:.1f}s")

    result = client.generate_structured(
        [{"role": "user", "content": "What is the capital of Egypt?"}], Capital
    )
    print("generate_structured ->", result.data)
    print("  model:", result.response.model)
    print("  usage:", result.response.usage, "| parse attempts:", result.parse_attempts)


if __name__ == "__main__":
    main()