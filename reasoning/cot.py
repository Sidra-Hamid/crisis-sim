import json
from reasoning.llm_client import llm_complete
from reasoning.react import mock_react_with_tools


def cot_plan(context, scratchpad: str = ""):
    """
    Chain-of-Thought style planning:
    - Ask LLM to reason step-by-step and output JSON {"commands":[...]}.
    - Fall back to greedy React if parsing fails.
    """
    prompt = (
        "You are a crisis response planner. "
        "Given the current state and recent thoughts, "
        "decide actions for agents. "
        "Return ONLY valid JSON: {\"commands\":[...]}\n\n"
        f"Context:\n{json.dumps(context)[:1500]}\n\n"
        f"Scratchpad:\n{scratchpad}\n"
    )

    txt = llm_complete(prompt, model="llama-3.3-70b-versatile", temperature=0.3)

    try:
        plan = json.loads(txt)
        if "commands" not in plan:
            raise ValueError("No commands key in JSON")
        return ("final", json.dumps(plan))
    except Exception:
        # Fallback to mock React planner
        fallback = mock_react_with_tools(context)
        return ("final", json.dumps(fallback))
