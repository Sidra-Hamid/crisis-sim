# reasoning/llm_client.py
import os
import json
from datetime import datetime

LOG_DIR = "logs/llm_calls"
os.makedirs(LOG_DIR, exist_ok=True)


def llm_complete(prompt: str, model: str = None, temperature: float = 0.2) -> str:
    """
    Centralized LLM call function.
    Routes to provider based on $LLM_PROVIDER env var.
    Providers supported: groq, gemini, mock.

    Always returns a string (the raw model response).
    """
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    response = ""

    if provider == "groq":
        try:
            from groq import Groq
            client = Groq(api_key=os.getenv("GROQ_API_KEY"))
            resp = client.chat.completions.create(
                model=model or "llama-3.3-70b-versatile",
                messages=[
                    {"role": "system", "content": "You are a rigorous crisis planner."},
                    {"role": "user", "content": prompt},
                ],
                temperature=temperature,
            )
            response = resp.choices[0].message.content
        except Exception as e:
            response = f"FinalAnswer: ERROR calling Groq: {e}"

    elif provider == "gemini":
        try:
            import google.generativeai as genai
            genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
            mdl = genai.GenerativeModel(model or "gemini-1.5-flash")
            resp = mdl.generate_content(prompt)
            response = resp.text
        except Exception as e:
            response = f"FinalAnswer: ERROR calling Gemini: {e}"

    else:
        # Deterministic mock return
        response = json.dumps({
            "commands": [
                {"type": "move", "to": [1, 1]},
                {"type": "act", "action_name": "pickup_survivor"}
            ]
        })

    # --- logging every call for debugging ---
    try:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        log_path = os.path.join(LOG_DIR, f"{provider}_{ts}.jsonl")
        with open(log_path, "w", encoding="utf-8") as f:
            json.dump({"provider": provider, "prompt": prompt, "response": response}, f, ensure_ascii=False, indent=2)
    except Exception:
        pass

    return response
