# Wumpus World AI — Architecture Documentation

This document describes the software architecture, agent paradigm, environment characteristics, and data flows of the Wumpus World AI project developed for the VTU 2022 Scheme (3rd Year CSE, Artificial Intelligence).

---

## 1. PEAS Specification

The Wumpus World agent follows the formal **PEAS** (Performance measure, Environment, Actuators, Sensors) framework:

| Element | Specification |
|---|---|
| **Performance Measure** | <ul><li>$+1000$ points for climbing out of the cave at `(1,1)` holding the gold.</li><li>$-1000$ points penalty for falling into a pit or being eaten by a live Wumpus.</li><li>$-1$ point penalty for each executed action.</li><li>$-9$ additional points penalty for shooting the arrow (total $-10$ for `Shoot`).</li></ul> |
| **Environment** | <ul><li>A $4 \times 4$ grid of rooms with solid boundary walls.</li><li>Agent always starts at `(1, 1)` facing `RIGHT`. Starting square is always safe (no pit, no Wumpus).</li><li>Gold and live Wumpus are placed in non-starting squares.</li><li>Pits are scattered across non-starting squares (default ~20% probability or deterministic placement).</li></ul> |
| **Actuators** | <ul><li>`Forward`: Move one room forward in current direction.</li><li>`TurnLeft`: Rotate $90^\circ$ counter-clockwise.</li><li>`TurnRight`: Rotate $90^\circ$ clockwise.</li><li>`Grab`: Pick up gold in current room.</li><li>`Shoot`: Fire the single arrow in the facing direction until hitting wall or Wumpus.</li><li>`Climb`: Escape the cave (only valid at room `(1, 1)`).</li></ul> |
| **Sensors (Percepts)** | <ul><li>`Stench`: Perceived in rooms orthogonally adjacent to the live Wumpus.</li><li>`Breeze`: Perceived in rooms orthogonally adjacent to any pit.</li><li>`Glitter`: Perceived if and only if gold is present in the current room.</li><li>`Bump`: Perceived when executing `Forward` into a boundary wall.</li><li>`Scream`: Perceived across the entire cave when the Wumpus is killed by an arrow.</li></ul> |

---

## 2. Environment Properties

According to Russell & Norvig's classification:

- **Partially Observable**: The agent only senses local percepts (`Stench`, `Breeze`, `Glitter`, `Bump`, `Scream`) for its current cell and does not observe distant rooms or hidden hazards directly.
- **Deterministic**: Outcomes of actions are strictly deterministic (e.g., `Forward` moves the agent 1 cell unless hitting a wall).
- **Sequential**: Current decisions and percepts accumulate into a logical knowledge base affecting future decisions.
- **Static**: The environment does not change while the agent is deciding its action (the Wumpus does not move).
- **Discrete**: The state space (grid coordinates), time steps, percepts, and action sets are discrete.
- **Single-Agent**: Only the autonomous agent executes actions; the Wumpus acts as a stationary obstacle.

---

## 3. High-Level Modular Architecture

The project is structured into 4 decoupled components:

```mermaid
graph TD
    subgraph Environment ["Environment Layer (environment.py)"]
        Env["WumpusEnvironment (4x4)"]
        State["Hidden State: Wumpus, Pits, Gold"]
        PGen["Percept Generator (Stench, Breeze, Glitter, Bump, Scream)"]
    end

    subgraph Logic ["Knowledge Layer (knowledge_base.py)"]
        KB["WumpusKnowledgeBase"]
        Prop["Propositional Symbols: P(x,y), W(x,y), B(x,y), S(x,y)"]
        MC["Model Checking / TT-Entails Engine"]
        Log["Reasoning Log"]
    end

    subgraph Agent ["Agent Layer (agent.py)"]
        Ag["WumpusAgent"]
        BFS["BFS Pathfinding (Safe Cells Only)"]
        Plan["Orientation & Action Planner"]
    end

    subgraph Runner ["Interface Layer (main.py)"]
        UI["GameRunner (CLI & Auto Loop)"]
    end

    Env -- "percepts dict" --> Ag
    Ag -- "tell(pos, percepts)" --> KB
    KB --> Prop --> MC --> Log
    KB -- "ask_safe_unvisited()" --> Ag
    Ag -- "BFS over kb.safe" --> BFS --> Plan
    Ag -- "step(action)" --> Env
    UI -. "orchestrates" .-> Env
    UI -. "orchestrates" .-> Ag
    UI -. "reads state & logs" .-> KB
```

### Module Responsibilities:
1. **`environment.py` (`WumpusEnvironment`)**:
   - Maintains hidden ground-truth positions (`wumpus_pos`, `gold_pos`, `pits`).
   - Executes actions, calculates exact score, updates game status (`game_over`, `won`).
   - Generates percept dictionaries without leaking internal attributes.
2. **`knowledge_base.py` (`WumpusKnowledgeBase`)**:
   - Maintains propositional beliefs: `breeze_cells`, `no_breeze_cells`, `stench_cells`, `no_stench_cells`.
   - Implements `tell()` and `ask_safe_unvisited()`.
   - Runs logical constraint propagation and model checking (TT-Entails) over unknown frontier cells.
   - Logs step-by-step reasoning explanations.
3. **`agent.py` (`WumpusAgent`)**:
   - Knowledge-based autonomous agent.
   - Plans paths exclusively through `kb.safe` using Breadth-First Search (BFS).
   - Generates minimal rotation sequences (`TurnLeft`, `TurnRight`) and `Forward` commands.
   - Manages exploration, gold grabbing, return journeys, and safe exit.
4. **`main.py` (`GameRunner`)**:
   - Provides rich CLI rendering of the 4×4 grid with agent orientation, hazard statuses, and reasoning logs.
   - Supports Step (`s`), Auto Run (`a`), Reset (`r`), Board Select (`b`), and Debug View (`d`).

---

## 4. Coordinate System & Orientations

- **Coordinate Convention**: `(col, row)` where `(1, 1)` is the **bottom-left** corner (AIMA standard).
  - Columns $1 \dots 4$ increase horizontally to the right.
  - Rows $1 \dots 4$ increase vertically upwards.
- **Orientations**:
  - `RIGHT`: $(+1, 0)$
  - `UP`: $(0, +1)$
  - `LEFT`: $(-1, 0)$
  - `DOWN`: $(0, -1)$
- **Rotations**:
  - `TurnLeft`: `RIGHT` $\to$ `UP` $\to$ `LEFT` $\to$ `DOWN` $\to$ `RIGHT`.
  - `TurnRight`: `RIGHT` $\to$ `DOWN` $\to$ `LEFT` $\to$ `UP` $\to$ `RIGHT`.
