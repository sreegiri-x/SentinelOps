"""Check a local SentinelOps instance with Ollama enabled and a model installed."""
import re

import httpx


def main():
    with httpx.Client(base_url="http://127.0.0.1:8000", timeout=45, trust_env=False) as client:
        def ask(question):
            response = client.post("/api/knowledge", json={"question": question})
            return response.raise_for_status().json()

        result = ask("How do I investigate SSH failures?")
        if result["mode"] != "ollama-assisted extractive retrieval":
            raise RuntimeError(f"Expected live inference, got {result['mode']}")
        source = next(s for s in result["sources"] if s["id"] == "KB-01")
        for line in result["answer"].split("\n\n"):
            tag, quote = line.split(" ", 1)
            assert tag == "[KB-01]" and quote in re.split(r"(?<=\.)\s+", source["text"])
        print(result["answer"])
        unrelated = ask("What is the capital of Mars?")
        assert unrelated["mode"] == "insufficient evidence" and not unrelated["sources"]
        print("Live Ollama citation and abstention checks passed")


if __name__ == "__main__":
    main()
