# reasoning/react.py
import os, json, re
from typing import Dict, Tuple
from .llm_client import llm_complete
from env.sensors import scan_with_noise

SYSTEM_PROMPT = (
    "You are a ReAct crisis planner. Observe the context, reason step-by-step, "
    "and then output a FINAL JSON object strictly following the Action JSON Schema. "
    "The FINAL JSON must be the last parseable JSON object in your response."
)

# ---------------- Mock fallback ----------------
def mock_react_with_tools(context: dict) -> dict:
    """Simple rule-based ReAct fallback for when provider==mock and legacy mode enabled."""
    commands = []
    agents = context.get("agents", [])
    fires = [tuple(p) for p in context.get("fires", [])]
    rubble = [tuple(p) for p in context.get("rubble", [])]
    survivors = [tuple(s["pos"]) for s in context.get("survivors", [])]
    hospitals = [tuple(h["pos"]) for h in context.get("hospitals", [])]

    def _manhattan(a, b): return abs(a[0]-b[0]) + abs(a[1]-b[1])
    def _nearest_from(pos, points): return min(points, key=lambda p: _manhattan(pos,p)) if points else None
    def _greedy_step(src, dst):
        if not dst: return src
        sx, sy = src; dx, dy = dst
        if sx < dx: return (sx+1, sy)
        if sx > dx: return (sx-1, sy)
        if sy < dy: return (sx, sy+1)
        if sy > dy: return (sx, sy-1)
        return src

    for a in agents:
        aid, kind, pos = a["id"], a.get("kind"), tuple(a.get("pos",(0,0)))
        if kind == "truck":
            if pos in fires:
                commands.append({"agent_id":aid,"type":"act","action_name":"extinguish_fire"})
            elif pos in rubble:
                commands.append({"agent_id":aid,"type":"act","action_name":"clear_rubble"})
            else:
                tgt = _nearest_from(pos, fires+rubble)
                if tgt: commands.append({"agent_id":aid,"type":"move","to":list(_greedy_step(pos,tgt))})
        elif kind == "medic":
            if a.get("carrying"):
                if pos in hospitals:
                    commands.append({"agent_id":aid,"type":"act","action_name":"drop_at_hospital"})
                else:
                    hpos = _nearest_from(pos,hospitals)
                    if hpos: commands.append({"agent_id":aid,"type":"move","to":list(_greedy_step(pos,hpos))})
            else:
                if pos in survivors:
                    commands.append({"agent_id":aid,"type":"act","action_name":"pickup_survivor"})
                else:
                    spos = _nearest_from(pos,survivors)
                    if spos: commands.append({"agent_id":aid,"type":"move","to":list(_greedy_step(pos,spos))})
        elif kind == "drone":
            # naive patrol
            nxt = (pos[0]+1,pos[1]) if pos[0]+1<context["width"] else (pos[0],(pos[1]+1)%context["height"])
            commands.append({"agent_id":aid,"type":"move","to":list(nxt)})

    return {"commands":commands}

# -------------- helpers ----------------
def _extract_json(txt:str):
    if not txt: return None
    for cand in re.findall(r'(\{(?:.|\n)*?\})', txt, re.DOTALL):
        try:
            parsed = json.loads(cand)
            if isinstance(parsed,dict) and "commands" in parsed: return parsed
        except: continue
    return None

def _write_tick_jsonl(lines):
    log_dir = os.getenv("PLANNER_LOG_DIR")
    tick = os.getenv("PLANNER_TICK","000")
    if not log_dir: return
    try:
        os.makedirs(log_dir,exist_ok=True)
        with open(os.path.join(log_dir,f"tick{int(tick):03d}.jsonl"),"w",encoding="utf-8") as f:
            for l in lines: f.write(json.dumps(l,ensure_ascii=False)+"\n")
    except: pass

# --------------- main entry ---------------
def react_plan(context:Dict,scratchpad:str="")->Tuple[str,str]:
    provider = os.getenv("LLM_PROVIDER","mock").lower()
    use_legacy = os.getenv("USE_LEGACY_MOCK","1")!="0"
    if provider=="mock" and use_legacy:
        plan = mock_react_with_tools(context)
        return ("final",json.dumps(plan))

    # Build messages
    system = SYSTEM_PROMPT
    user = "Context:\n"+json.dumps(context,indent=2)
    if scratchpad: user += "\n\nScratchpad:\n"+scratchpad
    msgs = [{"role":"system","content":system},{"role":"user","content":user}]

    resp = llm_complete(system+"\n\n"+user,temperature=0.25)
    msgs.append({"role":"assistant","content":resp})

    parsed = _extract_json(resp) or {"commands":[]}
    msgs.append({"role":"assistant","content":"FINAL_JSON: "+json.dumps(parsed)})

    _write_tick_jsonl(msgs)
    return ("final",json.dumps(parsed))
