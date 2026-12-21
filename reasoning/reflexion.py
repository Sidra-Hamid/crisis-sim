# reasoning/reflexion.py
import os
import json
import re
from typing import Dict, Tuple
from .llm_client import llm_complete
from reasoning.react import mock_react_with_tools

SYSTEM_PROMPT = (
    "You are a crisis planner. Produce an initial JSON plan (Action JSON Schema). Then critique "
    "that plan and output a refined FINAL JSON plan. The FINAL JSON must be the last parseable "
    "JSON object in your response and must follow the schema."
)


def _extract_json(text: str):
    if not text:
        return None
    candidates = re.findall(r'(\{(?:.|\n)*?\})', text, flags=re.DOTALL)
    for cand in candidates:
        try:
            parsed = json.loads(cand)
            if isinstance(parsed, dict) and "commands" in parsed:
                return parsed
        except Exception:
            continue
    m = re.search(r'(\{.*\})', text, flags=re.DOTALL)
    if m:
        try:
            parsed = json.loads(m.group(1))
            if "commands" in parsed:
                return parsed
        except Exception:
            pass
    return None


def _write_tick_jsonl(lines):
    log_dir = os.getenv("PLANNER_LOG_DIR")
    tick = os.getenv("PLANNER_TICK", "000")
    if not log_dir:
        return
    try:
        os.makedirs(log_dir, exist_ok=True)
        fname = f"tick{int(tick):03d}.jsonl"
        path = os.path.join(log_dir, fname)
        with open(path, "w", encoding="utf-8") as f:
            for l in lines:
                f.write(json.dumps(l, ensure_ascii=False) + "\n")
    except Exception:
        pass


def react_plan(context: Dict, scratchpad: str = "") -> Tuple[str, str]:
    """
    Reflexion-style planner wrapper used by planner.make_plan.
    Stage 1: ask LLM for an initial plan.
    Stage 2: ask LLM to critique and produce a refined final plan.
    Falls back to rule-based mock when provider == mock and USE_LEGACY_MOCK != "0".
    """
    provider = os.getenv("LLM_PROVIDER", "mock").lower()
    use_legacy = os.getenv("USE_LEGACY_MOCK", "1") != "0"
    if provider == "mock" and use_legacy:
        plan = mock_react_with_tools(context)
        return ("final", json.dumps(plan))

    system = SYSTEM_PROMPT
    user = "Context:\n" + json.dumps(context, indent=2)
    if scratchpad:
        user += "\n\nScratchpad:\n" + scratchpad

    jsonl_lines = [{"role": "system", "content": system}, {"role": "user", "content": user}]

    # Stage 1: initial plan
    prompt1 = system + "\n\n" + user + "\n\nPlease output an INITIAL JSON plan."
    resp1 = llm_complete(prompt1, temperature=0.25)
    jsonl_lines.append({"role": "assistant", "content": resp1})
    initial_plan = _extract_json(resp1) or {"commands": []}
    jsonl_lines.append({"role": "assistant", "content": "INITIAL_PLAN: " + json.dumps(initial_plan)})

    # Stage 2: critique + refined final plan
    prompt2 = (
        "Here is an initial plan:\n" + json.dumps(initial_plan, indent=2)
        + "\n\nContext:\n" + json.dumps(context, indent=2)
        + "\n\nPlease (briefly) list up to 3 issues you see in the initial plan and then output the REFINED FINAL JSON plan. "
        "The FINAL JSON must be the last parseable JSON object in your response."
    )
    resp2 = llm_complete(prompt2, temperature=0.2)
    jsonl_lines.append({"role": "assistant", "content": resp2})
    refined = _extract_json(resp2)
    final_plan = refined or initial_plan

    # Final line
    jsonl_lines.append({"role": "assistant", "content": "FINAL_JSON: " + json.dumps(final_plan)})

    _write_tick_jsonl(jsonl_lines)

    return ("final", json.dumps(final_plan))


# Keep compatibility for update_memory usage
def critique_and_update(transcript: str):
    """
    Maintain a short-term reflexion memory. Uses llm_complete to produce critic text and
    store in memory.json (append).
    """
    MEM_PATH = "memory.json"
    prompt = (
        "As a crisis ops critic, read the transcript and list exactly 3 mistakes "
        "and 3 concrete rules to apply next phase. One line per item.\n\nTranscript:\n" + transcript
    )
    txt = llm_complete(prompt, temperature=0.2)
    # append to memory.json
    try:
        mem = {"rules": []}
        if os.path.exists(MEM_PATH):
            try:
                mem = json.load(open(MEM_PATH, "r", encoding="utf-8"))
            except Exception:
                mem = {"rules": []}
        mem.setdefault("rules", []).append(txt)
        mem["rules"] = mem["rules"][-5:]
        json.dump(mem, open(MEM_PATH, "w", encoding="utf-8"), indent=2)
    except Exception:
        pass
    return txt


def apply_rules(plan: dict, context: dict) -> dict:
    """
    Apply reflexion rules to refine a plan.
    Uses the short-term LLM memory (via critique_and_update) to adjust the plan.

    Args:
        plan: dict containing {"commands": [...]}
        context: dict containing environment state / agent info

    Returns:
        dict: modified plan following reflexion rules
    """
    if not plan or "commands" not in plan:
        return {"commands": []}

    plan_summary = json.dumps(plan, indent=2)
    context_summary = json.dumps(context, indent=2)
    transcript = f"Plan:\n{plan_summary}\nContext:\n{context_summary}"

    crit_text = critique_and_update(transcript)

    new_commands = plan["commands"].copy()
    for line in crit_text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith("remove"):
            # Remove command by agent_id if mentioned
            for cmd in plan["commands"]:
                aid = str(cmd.get("agent_id"))
                if aid in line:
                    if cmd in new_commands:
                        new_commands.remove(cmd)
        elif line.lower().startswith("change"):
            pass

    return {"commands": new_commands}

