"""Diagnose the connection from the API to Ollama.

    python -m scripts.check_ollama                      # local
    docker compose exec backend python -m scripts.check_ollama
"""
from app.core.config import get_settings
from app.services.ai import ollama_client

if __name__ == "__main__":
    s = get_settings()
    st = ollama_client.status()
    print(f"OLLAMA_BASE_URL = {s.ollama_base_url}\nOLLAMA_MODEL    = {s.ollama_model}")
    if st["reachable"]:
        print("Reachable: yes. Installed models:", ", ".join(st.get("installed_models") or []) or "none")
    else:
        print("Reachable: NO -", st.get("error"))
    print("Model ready:", "yes" if st["model_available"] else "NO")
    if st.get("action_required"):
        print("\nWhat to do:", st["action_required"])
    raise SystemExit(0 if st["model_available"] else 1)
