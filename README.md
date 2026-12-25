# Wumpus World AI — VTU 2022 Scheme

A complete, production-grade $4 \times 4$ Wumpus World simulation demonstrating **Knowledge-Based Agents**, **Propositional Logic**, **Model Checking (TT-Entails)**, and **BFS Pathfinding**.

Built as an academic Artificial Intelligence project for 3rd-year Computer Science & Engineering (VTU 2022 Scheme).

---

## Table of Contents

1. [PEAS Specification](#peas-specification)
2. [Environment Properties](#environment-properties)
3. [Propositional Logic & Knowledge Base](#propositional-logic--knowledge-base)
4. [Agent Architecture & Decision Workflow](#agent-architecture--decision-workflow)
5. [BFS Pathfinding & Orientation Planning](#bfs-pathfinding--orientation-planning)
6. [Three Demonstration Boards](#three-demonstration-boards)
7. [Installation & Setup](#installation--setup)
8. [Execution Instructions](#execution-instructions)
9. [Testing & Verification](#testing--verification)
10. [Documentation Links](#documentation-links)

---

## PEAS Specification

The agent strictly follows Russell & Norvig's formal PEAS model:

| Element | Description |
|---|---|
| **Performance Measure** | <ul><li>$+1000$ points for successfully climbing out of the cave at `(1,1)` with the gold.</li><li>$-1000$ points penalty for falling into a pit or being eaten by a live Wumpus.</li><li>$-1$ point penalty for each executed action.</li><li>$-9$ additional points penalty for shooting the arrow (total $-10$ for `Shoot`).</li></ul> |
| **Environment** | $4 \times 4$ grid of rooms bounded by solid walls. Coordinates are $(col, row)$ with `(1,1)` as the bottom-left corner. Starting square is always hazard-free. |
| **Actuators** | `Forward`, `TurnLeft`, `TurnRight`, `Grab`, `Shoot`, `Climb`. |
| **Sensors** | `Stench`, `Breeze`, `Glitter`, `Bump`, `Scream`. |

---

## Environment Properties

- **Partially Observable**: The agent only perceives local signals in its current room.
- **Deterministic**: Action outcomes are exact and predictable.
- **Sequential**: Previous percepts form an accumulated knowledge base that determines future decisions.
- **Static**: Hazards do not move while the agent is deciding.
- **Discrete**: Rooms, orientations, and time steps are discrete.
- **Single-Agent**: Only the autonomous explorer acts in the cave.

---

## Propositional Logic & Knowledge Base

### Propositional Symbols
- $P_{x,y}$: Pit at cell $(x,y)$.
- $W_{x,y}$: Live Wumpus at cell $(x,y)$.
- $B_{x,y}$: Breeze perceived at $(x,y)$.
- $S_{x,y}$: Stench perceived at $(x,y)$.
- $G_{x,y}$: Glitter perceived at $(x,y)$.
- $OK_{x,y}$: Cell $(x,y)$ is guaranteed safe ($\neg P_{x,y} \land \neg W_{x,y}$).

### Logical Axioms & Rules
1. **Initial Square**: $\neg P_{1,1} \land \neg W_{1,1} \implies OK_{1,1}$
2. **Breeze Rule**: $B_{x,y} \iff \bigvee_{(x',y') \in \text{Adj}(x,y)} P_{x',y'}$
   - Negative Breeze: $\neg B_{x,y} \implies \bigwedge_{(x',y') \in \text{Adj}(x,y)} \neg P_{x',y'}$
3. **Stench Rule**: $S_{x,y} \iff \bigvee_{(x',y') \in \text{Adj}(x,y)} W_{x',y'}$
   - Negative Stench: $\neg S_{x,y} \implies \bigwedge_{(x',y') \in \text{Adj}(x,y)} \neg W_{x',y'}$
4. **Safety Rule**: $OK_{x,y} \iff \neg P_{x,y} \land \neg W_{x,y}$

### TELL and ASK Operations
- **`tell(pos, percepts)`**: Ingests percepts, updates positive/negative percept histories, updates Wumpus state upon `Scream`, and triggers inference.
- **`ask_safe_unvisited()`**: Returns all coordinates entailed safe that have not yet been visited.

### Model Checking (TT-Entails)
Rather than guessing or assuming safety from ignorance, the KB performs model checking over unknown frontier cells. A cell is marked safe **only if in every consistent model**, it contains neither a pit nor a live Wumpus. Cells with ambiguous hazards remain marked `?P` or `?W` and are avoided.

---

## Agent Architecture & Decision Workflow

The `WumpusAgent` operates autonomously without accessing hidden environment state:

```mermaid
flowchart TD
    Start([Percept Received]) --> Tell["kb.tell(pos, percepts)"]
    Tell --> GoldCheck{Glitter detected?}
    GoldCheck -- Yes --> Grab[Action: Grab]
    GoldCheck -- No --> HoldGold{Holding gold?}
    HoldGold -- Yes --> AtHome{At (1,1)?}
    AtHome -- Yes --> Climb[Action: Climb (WIN!)]
    AtHome -- No --> PlanHome[Plan BFS Path to (1,1)] --> ExecQueue[Execute Next Queued Action]
    HoldGold -- No --> QueueCheck{Action queue empty?}
    QueueCheck -- No --> ExecQueue
    QueueCheck -- Yes --> QueryKB["Query kb.ask_safe_unvisited()"]
    QueryKB --> HasSafe{Safe unvisited cells exist?}
    HasSafe -- Yes --> PlanSafe[Plan BFS Path to nearest safe cell] --> ExecQueue
    HasSafe -- No --> ShootCheck{Confirmed Wumpus in-line & Arrow available?}
    ShootCheck -- Yes --> ShootWumpus[Align & Action: Shoot]
    ShootCheck -- No --> SafeRetreat[Plan BFS Path to (1,1) & Action: Climb]
```

---

## BFS Pathfinding & Orientation Planning

- **Shortest Path via BFS**: Traverses strictly across confirmed safe rooms (`kb.safe`).
- **Orientation Awareness**: Calculates minimal rotations to face the target room:
  - $0^\circ$ difference: no turns.
  - $90^\circ$ CCW: `["TurnLeft"]`.
  - $90^\circ$ CW: `["TurnRight"]`.
  - $180^\circ$: `["TurnLeft", "TurnLeft"]`.
- Generates precise sequence of `TurnLeft`, `TurnRight`, and `Forward` commands.

---

## Three Demonstration Boards

The simulation includes 3 deterministic configurations to demonstrate AI capabilities:

| Board | Description | Expected Agent Behaviour |
|---|---|---|
| **Board 1: Standard Textbook Layout** | Russell & Norvig Fig 7.2. Wumpus at `(1,3)`, Gold at `(2,3)`, Pits at `(3,1), (3,3), (4,4)`. | Safe exploration through `(1,1) -> (2,1) -> (1,2) -> (2,2) -> (2,3)`, collects gold, returns to `(1,1)`, climbs out with **Score > 900 (WON)**. |
| **Board 2: Multi-Clue Deduction** | Wumpus at `(1,3)`, Gold at `(3,2)`, Pit at `(3,1)`. | Senses Breeze at `(2,1)` and clean at `(1,2)`. Combines clues to prove `(3,1)` is a confirmed Pit ($P!$) and `(2,2)` is safe. Reaches gold and climbs with **Score > 900 (WON)**. |
| **Board 3: No Safe Move Left** | Wumpus at `(2,1)`, Pit at `(1,2)`, Gold at `(4,4)`. | At `(1,1)`, senses Breeze and Stench. Identifies both `(1,2)` and `(2,1)` as possible hazards (`?P?W`). Refuses to gamble; climbs out at step 1 with **Score: -1 (Safely Avoided Death)**. |

---

## Installation & Setup

### Prerequisites
- Python 3.8+ (tested on Python 3.14.7).
- `pytest` for automated test execution.

### Setup Steps
```bash
# 1. Navigate to project directory
cd wumpus-world-vtu

# 2. Install dependencies
pip install -r requirements.txt
```

---

## Execution Instructions

### 1. Web Browser Interface (Localhost)
```bash
python app.py
```
Open your browser and navigate to:
**http://127.0.0.1:5000**

Features:
- Live $4 \times 4$ visual board with agent orientation indicator.
- Step, Auto Run, Pause, and Reset controls.
- Board switcher (Board 1, Board 2, Board 3, Random).
- Hidden ground-truth debug view toggle.
- Real-time propositional AI reasoning log.

### 2. Interactive CLI Mode
```bash
python main.py
```
**Interactive Controls:**
- `s` or Enter: Step forward one action.
- `a`: Auto run continuously until termination.
- `r`: Reset current board.
- `b`: Switch demonstration board (1, 2, 3, or random).
- `d`: Toggle hidden-board debug view (reveals ground-truth hazards).
- `q`: Quit.

### 2. Automated Run Mode (Headless / Scripted)
```bash
# Run Board 1 automatically
python main.py --board 1 --auto --speed 0.05

# Run Board 2 with hidden debug view
python main.py --board 2 --auto --debug --speed 0.05

# Run Board 3 (safe retreat demonstration)
python main.py --board 3 --auto --speed 0.05
```

---

## Testing & Verification

Run the full automated test suite:
```bash
pytest tests/ -v
```

### Test Suite Breakdown (84 tests, 100% Pass)
- `tests/test_environment.py` (60 tests): Initial state, percept generation, movement, rotation, shooting, death, gold, climbing, scoring.
- `tests/test_knowledge_base.py` (9 tests): Propositional rules, negative/positive percepts, single-Wumpus logic, Scream handling, model checking.
- `tests/test_agent.py` (8 tests): BFS pathfinding, rotation sequences, gold collection, retreat under uncertainty.
- `tests/test_integration.py` (7 tests): Full autonomous runs on Boards 1, 2, 3; agent encapsulation; dead Wumpus traversal; `GameRunner` rendering & controls.

See the complete [Testing Report](docs/testing_report.md) for details.

---

## Documentation Links

- [Architecture & PEAS Specification](docs/architecture.md)
- [Propositional Logic & Model Checking](docs/logic_explanation.md)
- [Comprehensive Testing Report](docs/testing_report.md)

---

## Academic Information

- **Course**: Artificial Intelligence (VTU 2022 Scheme)
- **Year/Semester**: 3rd Year B.E. / Computer Science & Engineering
- **Curriculum Alignment**: Knowledge Representation, Propositional Logic, Logical Entailment, Model Checking (AIMA Chapter 7).
