# Wumpus World AI — Testing Report

## Overview
Comprehensive test suite executed for the 4×4 Wumpus World AI simulation.
All tests were executed using `pytest` under Python 3.14.7.

## Test Summary

| Test Suite | File | Tests Count | Status | Execution Time |
|---|---|---|---|---|
| Environment Suite | `tests/test_environment.py` | 60 | ✅ PASSED | 0.05s |
| Knowledge Base Suite | `tests/test_knowledge_base.py` | 9 | ✅ PASSED | 0.01s |
| Autonomous Agent Suite | `tests/test_agent.py` | 8 | ✅ PASSED | 0.01s |
| Integration & Interface Suite | `tests/test_integration.py` | 7 | ✅ PASSED | 0.02s |
| **Total** | | **84** | **100% PASS** | **0.09s** |

---

## Detailed Test Verification

### 1. Environment Verification (`test_environment.py` — 60 tests)
- **Initial State (10 tests)**: Start at (1,1), facing RIGHT, arrow=True, gold=False, score=0, game_over=False, won=False, size=4, start cell safe, fixed board overrides.
- **Grid Adjacency (4 tests)**: Corner cells (2 neighbours), edge cells (3 neighbours), interior cells (4 neighbours).
- **Percepts (10 tests)**: Stench generation near live Wumpus; dead Wumpus produces no stench; Breeze near single and multiple pits; Glitter on gold cell before and after Grab; Bump on wall collisions; Scream on arrow kill.
- **Movement & Collisions (9 tests)**: Forward in all 4 cardinal directions; wall collisions (Bump) on left, bottom, right, and top boundaries with position preservation.
- **Rotation (3 tests)**: Counter-clockwise (`TurnLeft`) and clockwise (`TurnRight`) cycles through all 4 orientations without modifying coordinates.
- **Shooting Mechanics (6 tests)**: Arrow hits and kills Wumpus in-line; arrow misses when Wumpus is out of line; shooting without arrow; -10 arrow score penalty; entering dead Wumpus cell is safe.
- **Death Scenarios (5 tests)**: Death by pit (-1000 penalty); death by live Wumpus (-1000 penalty); actions ignored once game_over is True.
- **Gold Collection (4 tests)**: Grab gold sets `has_gold = True`; Grab on empty cell does nothing; Glitter disappears after collection.
- **Climbing (3 tests)**: Climb at (1,1) with gold awards +1000 and sets `won = True`; Climb at (1,1) without gold terminates without win; Climb at non-(1,1) cell has no effect.
- **Scoring (4 tests)**: -1 action cost; +1000 win reward; composite multi-step game score calculation.
- **Invalid Actions (2 tests)**: Unrecognised action strings and wrong case raise `ValueError`.

### 2. Knowledge Base Verification (`test_knowledge_base.py` — 9 tests)
- **Initial Knowledge State (2 tests)**: Start cell (1,1) marked safe; initial safe unvisited returns `{(1,1)}`.
- **TELL & Negative Inference (3 tests)**:
  - Clean start cell at (1,1) entails (1,2) and (2,1) as safe unvisited cells.
  - Negative Breeze entails all adjacent cells are proven NOT Pit.
  - Negative Stench entails all adjacent cells are proven NOT Wumpus.
- **Multi-Clue Hazard Deduction (3 tests)**:
  - Positive Breeze with 1 unknown neighbour confirms pit location.
  - Positive Stench combined with negative stench cell narrows single Wumpus candidate to confirmed location.
  - Model checking consistency functions `_is_pit_model_consistent` and `_is_wumpus_model_consistent` verified against valid and invalid truth assignments.
- **Scream Handling (1 test)**: Scream percept eliminates Wumpus threat, updates `wumpus_alive = False`, and unlocks previously blocked safe cells.

### 3. Agent & BFS Pathfinding (`test_agent.py` — 8 tests)
- **Initialization (1 test)**: Correct assignment of knowledge base, start position, orientation, and empty action queue.
- **BFS Pathfinding (3 tests)**: Start equals goal; unreachable destination outside safe set returns `None`; multi-hop BFS path correctly traversed across confirmed safe cells only.
- **Action Sequence Generation (1 test)**: Orientation-aware turn planning (`TurnLeft`, `TurnRight`, `TurnLeft` $\times 2$, `Forward`).
- **Autonomous Decisions (3 tests)**: Automatic Grab on Glitter; return journey planning to (1,1) and Climb with gold; no-safe-move uncertainty handling triggers safe retreat and Climb.

### 4. Integration & Demonstration Boards (`test_integration.py` — 7 tests)
- **Board 1 (Standard Textbook Layout)**: Complete autonomous exploration, gold discovery at (2,3), safe return to (1,1), Climb out, final score > 900 (`won=True`).
- **Board 2 (Multi-Clue Deduction)**: Autonomous multi-cell deduction confirms pit at (3,1), unlocks path via (2,2) to gold at (3,2), safe return to (1,1), Climb out (`won=True`).
- **Board 3 (No Safe Move Left)**: Immediate Breeze + Stench at (1,1); agent detects both (1,2) and (2,1) as potential hazards; refuses to gamble, safely climbs at step 1 (`score=-1`, avoids death).
- **Security & Integrity (1 test)**: Verified agent and knowledge base never access hidden environment fields.
- **Dead Wumpus Navigation (1 test)**: Arrow kill followed by entering the cell without death.
- **GameRunner Interface (2 tests)**: Initialization, step stepping, reset with board switching, and full CLI rendering capture verified.
