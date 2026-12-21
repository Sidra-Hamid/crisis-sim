# server.py — Mesa 1.2.1 compatible, robust config handling

import yaml
from typing import Dict, Tuple, Iterable
from mesa.visualization.modules import CanvasGrid, ChartModule, TextElement
from mesa.visualization.ModularVisualization import ModularServer
from env.world import CrisisModel
from env.agents import DroneAgent, MedicAgent, TruckAgent, Survivor
import os
from env.agents import DroneAgent, MedicAgent, TruckAgent, Survivor, CellBackground


STRATEGY = os.getenv("GUI_STRATEGY", "react")  # default strategy for GUI
MAP_PATH = os.getenv("GUI_MAP", "configs/map_small.yaml")  # pickable via env
SEED = 42
CANVAS_W = 600
CANVAS_H = 600


# ---------------- Portrayal ----------------

'''def agent_portrayal(agent):
    if agent is None:
        return

    # First get the base environment cell color
    if hasattr(agent, "model") and hasattr(agent, "pos"):
        x, y = agent.pos
        cell_p = cell_portrayal(agent.model.cell_type(x, y))
    else:
        cell_p = None

    # Then draw the agent
    p = {"Layer": 1, "Filled": "true"}

    if isinstance(agent, DroneAgent):
        p.update({
            "Shape": "triangle",
            "Color": "#00bcd4",
            "scale": 0.8,
            "heading_x": 0.0, "heading_y": 1.0
        })
        p["Layer"] = 2

    elif isinstance(agent, MedicAgent):
        color = "#2ecc71" if not getattr(agent, "carrying", False) else "#1e8449"
        p.update({"Shape": "circle", "Color": color, "r": 0.5})
        p["Layer"] = 3

    elif isinstance(agent, TruckAgent):
        p.update({"Shape": "rect", "Color": "#3498db", "w": 0.9, "h": 0.9})
        p["Layer"] = 2

    elif isinstance(agent, Survivor):
        p.update({"Shape": "circle", "Color": "#f1c40f", "r": 0.35})
        p["Layer"] = 1

    else:
        p.update({"Shape": "circle", "Color": "#aaaaaa", "r": 0.3})
        p["Layer"] = 1

    # ✅ Merge: if there’s a cell background, use its color as stroke
    if cell_p:
        p["stroke_color"] = cell_p["Color"]
        p["stroke_width"] = 1

    return p
'''

def cell_portrayal(cell_type):
    """Return the base color for each cell type."""
    mapping = {
        "road": {"Color": "#bdc3c7"},
        "fire": {"Color": "#e74c3c"},
        "rubble": {"Color": "#7f8c8d"},
        "hospital": {"Color": "#9b59b6"},
        "depot": {"Color": "#f39c12"},
        "water": {"Color": "#3498db"},
        "tool": {"Color": "#2c3e50"},
    }
    return mapping.get(cell_type, {"Color": "#ffffff"})  # default white

def agent_portrayal(agent):
    if agent is None:
        return

    portrayal = {}

    # Environment background
    if isinstance(agent, CellBackground):
        if agent.cell_type == "road":
            portrayal = {"Shape": "rect", "w": 1, "h": 1,
                         "Filled": "true", "Color": "#e0e0e0", "Layer": 0}
        elif agent.cell_type == "fire":
            portrayal = {"Shape": "rect", "w": 1, "h": 1,
                         "Filled": "true", "Color": "red", "Layer": 0}
        elif agent.cell_type == "rubble":
            portrayal = {"Shape": "rect", "w": 1, "h": 1,
                         "Filled": "true", "Color": "brown", "Layer": 0}
        elif agent.cell_type == "hospital":
            portrayal = {"Shape": "rect", "w": 1, "h": 1,
                         "Filled": "true", "Color": "green", "Layer": 0}
        elif agent.cell_type == "depot":
            portrayal = {"Shape": "rect", "w": 1, "h": 1,
                         "Filled": "true", "Color": "gray", "Layer": 0}

    # Survivors
    elif isinstance(agent, Survivor):
        portrayal = {"Shape": "circle", "r": 0.5, "Filled": "true",
                     "Color": "#f1c40f", "Layer": 1}

    # Medics
    elif isinstance(agent, MedicAgent):
        portrayal = {"Shape": "circle", "r": 0.5, "Filled": "true",
                     "Color": "green", "Layer": 2}

    # Trucks
    elif isinstance(agent, TruckAgent):
        portrayal = {"Shape": "rect", "w": 0.9, "h": 0.9, "Filled": "true",
                     "Color": "#3498db", "Layer": 2}

    # Drones
    elif isinstance(agent, DroneAgent):
        portrayal = {"Shape": "triangle", "scale": 0.8, "Filled": "true",
                     "Color": "#00bcd4", "Layer": 2}

    return portrayal


def cell_portrayal(ct: str):
    """Background portrayal for environment cells."""
    if ct == "fire":
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true", "Layer": 0, "Color": "red"}
    elif ct == "hospital":
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true", "Layer": 0, "Color": "green"}
    elif ct == "rubble":
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true", "Layer": 0, "Color": "brown"}
    elif ct == "depot":
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true", "Layer": 0, "Color": "gray"}
    elif ct == "building":
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true", "Layer": 0, "Color": "black"}
    return None


def portray_cell_with_env(agent):
    """Return a single dict portrayal combining background cell + agent."""
    base_color = None
    if hasattr(agent, "model") and hasattr(agent, "pos"):
        x, y = agent.pos
        ct = agent.model.cell_type(x, y)
        cell_p = cell_portrayal(ct)
        if cell_p:
            base_color = cell_p["Color"]

    # Start with agent portrayal
    p = agent_portrayal(agent)

    if p and base_color:
        # Blend: agent keeps its shape, background color becomes stroke
        p["stroke_color"] = base_color
        p["stroke_width"] = 2
        return p
    elif p:
        return p
    elif base_color:
        # no agent, just background
        return {"Shape": "rect", "w": 1, "h": 1, "Filled": "true",
                "Layer": 0, "Color": base_color}
    return None

'''def portray_cell_with_env(agent):
    """Draw environment cell + agent if present (always return list of dicts)."""
    portrayals = []

    if hasattr(agent, "model") and hasattr(agent, "pos"):
        x, y = agent.pos
        ct = agent.model.cell_type(x, y)
        cell_p = cell_portrayal(ct)
        if cell_p:
            portrayals.append(cell_p)

    agent_p = agent_portrayal(agent)
    if agent_p:
        portrayals.append(agent_p)

    return portrayals'''

# ---------------- Config helpers ----------------

def load_cfg(path: str) -> Dict:
    if not os.path.exists(path):
        return {}
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _iter_points_from_cfg(cfg: Dict) -> Iterable[Tuple[int, int]]:
    depot = cfg.get("depot")
    if isinstance(depot, (list, tuple)) and len(depot) == 2:
        yield (int(depot[0]), int(depot[1]))

    for key in ("hospitals", "rubble", "initial_fires", "buildings"):
        for item in cfg.get(key, []) or []:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                yield (int(item[0]), int(item[1]))

    for s in (cfg.get("survivors_list") or []):
        if isinstance(s, dict) and "pos" in s and isinstance(s["pos"], (list, tuple)) and len(s["pos"]) == 2:
            yield (int(s["pos"][0]), int(s["pos"][1]))
        elif isinstance(s, (list, tuple)) and len(s) == 2:
            yield (int(s[0]), int(s[1]))


def infer_grid_size(cfg: Dict, default: Tuple[int, int] = (20, 20)) -> Tuple[int, int]:
    grid = cfg.get("grid") or {}
    if isinstance(grid, dict) and "w" in grid and "h" in grid:
        return int(grid["w"]), int(grid["h"])

    if "width" in cfg and "height" in cfg:
        return int(cfg["width"]), int(cfg["height"])

    max_x = max_y = -1
    for (x, y) in _iter_points_from_cfg(cfg):
        if x > max_x: max_x = x
        if y > max_y: max_y = y
    if max_x >= 0 and max_y >= 0:
        return max_x + 1, max_y + 1

    return default


# ---------------- UI panels ----------------

class StatsPanel(TextElement):
    def render(self, model) -> str:
        on_map = sum(
            1 for a in model.schedule.agents
            if a.__class__.__name__ == "Survivor"
            and not getattr(a, "_picked", False)
            and not getattr(a, "_dead", False)
        )
        carrying_now = sum(
            1 for a in model.schedule.agents
            if a.__class__.__name__ == "MedicAgent" and getattr(a, "carrying", False)
        )
        queued = sum(len(q) for q in getattr(model, "hospital_queues", {}).values())
        total = getattr(model, "total_survivors", None)
        if total is None:
            total = on_map + carrying_now + queued + model.rescued + model.deaths

        return (
            f"Step: {getattr(model, 'time', 0)}  |  "
            f"Rescued: {model.rescued}  |  "
            f"In medic arms: {carrying_now}  |  "
            f"In hospital queue: {queued}  |  "
            f"On map: {on_map}  |  "
            f"Deaths: {model.deaths}  |  "
            f"Fires extinguished: {model.fires_extinguished}  |  "
            f"Rubble cleared: {model.roads_cleared}  |  "
            f"Battery recharges: {getattr(model, 'recharges', 0)}  |  "
            f"Hospital overflow: {getattr(model, 'hospital_overflow_events', 0)}"
        )


class LegendPanel(TextElement):
    def render(self, model) -> str:
        return (
            '<div style="font-family: sans-serif; line-height: 1.4; margin:6px 0;">'
            '<strong>Legend</strong> — '
            '<span style="background:red;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Fire '
            '<span style="background:green;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Hospital '
            '<span style="background:brown;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Rubble '
            '<span style="background:gray;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Depot '
            '<span style="background:black;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Building '
            '<span style="background:#3498db;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Truck '
            '<span style="background:#2ecc71;border-radius:50%;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Medic '
            '<span style="background:#f1c40f;border-radius:50%;width:12px;height:12px;display:inline-block;margin:0 6px;"></span> Survivor '
            '<span style="border-left:7px solid transparent;border-right:7px solid transparent;'
            'border-bottom:12px solid #00bcd4;display:inline-block;margin:0 6px;"></span> Drone '
            '</div>'
        )


# ---------------- Launch ----------------

def launch(port: int = 8521):
    cfg = load_cfg(MAP_PATH)
    width, height = infer_grid_size(cfg, default=(20, 20))

    grid = CanvasGrid(agent_portrayal, 20, 20, 500, 500)

    charts = ChartModule(
        [
            {"Label": "rescued", "Color": "Black"},
            {"Label": "deaths", "Color": "Red"},
            {"Label": "fires_extinguished", "Color": "Blue"},
        ],
        data_collector_name="datacollector",
    )

    legend = LegendPanel()
    stats = StatsPanel()

    # ✅ Pass STRATEGY into CrisisModel via model_kwargs
    server = ModularServer(
        CrisisModel,
        [legend, stats, grid, charts],
        "CrisisSim",
        {
            "width": width,
            "height": height,
            "rng_seed": SEED,
            "config": cfg,
            "render": True,
            "strategy": STRATEGY,  # <-- NEW
        },
    )
    server.port = port
    print(f"Starting web UI at http://127.0.0.1:{port}  (Ctrl+C to stop)")
    server.launch()


if __name__ == "__main__":
    launch(port=8522)
