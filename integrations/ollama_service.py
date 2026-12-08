"""Local, free AI through Ollama (https://ollama.com). Nothing leaves your computer."""
import requests
import config


def status():
    """Returns (running, list of installed model names)."""
    try:
        r = requests.get(f"{config.OLLAMA_HOST}/api/tags", timeout=3)
        return True, [m["name"] for m in r.json().get("models", [])]
    except Exception:
        return False, []


def generate(prompt, model=None):
    """Returns (ok, text or error)."""
    try:
        r = requests.post(f"{config.OLLAMA_HOST}/api/generate", timeout=180,
                          json={"model": model or config.OLLAMA_MODEL, "prompt": prompt, "stream": False,
                                "options": {"temperature": 0.8}})
        if r.ok:
            return True, r.json().get("response", "").strip()
        return False, r.text[:200]
    except requests.RequestException as e:
        return False, f"Ollama is not reachable at {config.OLLAMA_HOST} ({e})"
