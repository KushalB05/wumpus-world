# Wumpus World AI — Propositional Logic & Inference Explanation

This document details the knowledge representation, propositional logic rules, inference algorithms, and model checking procedures used by the Knowledge Base.

---

## 1. Propositional Symbols

For each cell $(x,y)$ on the $4 \times 4$ grid ($x, y \in \{1, 2, 3, 4\}$):

| Symbol | Meaning |
|---|---|
| $P_{x,y}$ | There is a Pit in room $(x,y)$. |
| $W_{x,y}$ | There is a live Wumpus in room $(x,y)$. |
| $B_{x,y}$ | A Breeze is perceived in room $(x,y)$. |
| $S_{x,y}$ | A Stench is perceived in room $(x,y)$. |
| $G_{x,y}$ | A Glitter is perceived in room $(x,y)$. |
| $OK_{x,y}$ | Room $(x,y)$ is guaranteed safe (neither a pit nor a live Wumpus). |

---

## 2. Core Propositional Rules & Axioms

### Axiom 1: Initial Safe Room
The agent always enters at $(1, 1)$, which is guaranteed hazard-free:
$$\neg P_{1,1} \land \neg W_{1,1} \implies OK_{1,1}$$

### Axiom 2: Breeze Equivalence (Pit Rule)
A Breeze is perceived at $(x,y)$ if and only if at least one orthogonally adjacent cell contains a Pit:
$$B_{x,y} \iff \bigvee_{(x',y') \in \text{Adj}(x,y)} P_{x',y'}$$

From this equivalence, two critical directional implications follow:
1. **Negative Breeze (No Pit Nearby)**:
   $$\neg B_{x,y} \implies \bigwedge_{(x',y') \in \text{Adj}(x,y)} \neg P_{x',y'}$$
   *If no breeze is sensed at $(x,y)$, every adjacent room is proven pit-free.*
2. **Positive Breeze (Pit Constraint)**:
   $$B_{x,y} \implies \bigvee_{(x',y') \in \text{Adj}(x,y)} P_{x',y'}$$
   *If a breeze is sensed, at least one neighbour must contain a pit.*

### Axiom 3: Stench Equivalence (Wumpus Rule)
A Stench is perceived at $(x,y)$ if and only if at least one orthogonally adjacent cell contains the live Wumpus:
$$S_{x,y} \iff \bigvee_{(x',y') \in \text{Adj}(x,y)} W_{x',y'}$$

1. **Negative Stench (No Wumpus Nearby)**:
   $$\neg S_{x,y} \implies \bigwedge_{(x',y') \in \text{Adj}(x,y)} \neg W_{x',y'}$$
   *If no stench is sensed at $(x,y)$, every adjacent room is proven Wumpus-free.*
2. **Positive Stench (Wumpus Constraint)**:
   $$S_{x,y} \implies \bigvee_{(x',y') \in \text{Adj}(x,y)} W_{x',y'}$$

### Axiom 4: Single Wumpus Rule
There is at most one Wumpus in the entire cave:
$$\forall (x_1, y_1) \neq (x_2, y_2), \quad \neg (W_{x_1, y_1} \land W_{x_2, y_2})$$

### Axiom 5: Safety Entailment Rule
A cell is guaranteed safe if and only if it is proven not to contain a pit and not to contain a live Wumpus:
$$OK_{x,y} \iff \neg P_{x,y} \land \neg W_{x,y}$$

---

## 3. TELL Operation

When the agent visits cell $(x,y)$ and receives percept dictionary $\{Stench, Breeze, Glitter, Bump, Scream\}$:
1. $(x,y)$ is marked as visited and proven safe.
2. If `Scream` is True:
   - `wumpus_alive` is set to `False`.
   - All $W_{x',y'}$ propositions are marked False.
3. If `Breeze` is False:
   - All $(x',y') \in \text{Adj}(x,y)$ are recorded in `proven_not_pit`.
4. If `Breeze` is True:
   - $(x,y)$ is added to `breeze_cells`.
5. If `Stench` is False:
   - All $(x',y') \in \text{Adj}(x,y)$ are recorded in `proven_not_wumpus`.
6. If `Stench` is True:
   - $(x,y)$ is added to `stench_cells`.
7. Calls `_infer()` to run propositional constraint propagation and model checking.

---

## 4. Model Checking & Logical Entailment (TT-Entails)

### Why Model Checking?
In propositional logic, a sentence $\alpha$ is entailed by Knowledge Base $KB$ ($KB \models \alpha$) if and only if $\alpha$ is true in **every model** where $KB$ is true ($M(KB) \subseteq M(\alpha)$).

Rather than guessing or using simple adjacency heuristics, `WumpusKnowledgeBase` validates whether a cell is safe or hazardous through formal model consistency:

### Pit Model Enumeration over the Frontier:
1. Let the **Pit Frontier** be the set of unvisited cells adjacent to visited cells whose pit status is still unknown.
2. The KB enumerates all possible truth assignments for the frontier:
   $$\text{Assignments} \in \{True, False\}^{|\text{Frontier}|}$$
3. Each model $M$ is evaluated via `_is_pit_model_consistent(M)`:
   - For every visited cell with Breeze, at least one neighbour in $M$ must have $P=True$.
   - For every visited cell without Breeze, all neighbours must have $P=False$.
   - Known safe cells cannot have $P=True$.
4. **Entailment Evaluation**:
   - If in **ALL** consistent models, $P_{x,y} = False$, then $KB \models \neg P_{x,y}$ ($\implies (x,y)$ is proven pit-free).
   - If in **ALL** consistent models, $P_{x,y} = True$, then $KB \models P_{x,y}$ ($\implies (x,y)$ is a confirmed pit).
   - If in some models $P_{x,y} = True$ and in others $False$, $(x,y)$ remains a **possible pit** (`?P`) and is **never marked safe**.

### Single-Wumpus Deduction:
1. Since there is at most one Wumpus, candidate cells are filtered against all Stench and No-Stench observations:
   - Must be adjacent to all visited cells where `Stench` was sensed.
   - Must NOT be adjacent to any visited cell where `Stench` was absent.
2. If exactly one candidate cell satisfies all constraints, it is entailed as `confirmed_wumpus` ($W!$).
3. All other cells $(x,y) \neq (w_x, w_y)$ are entailed as $\neg W_{x,y}$.

---

## 5. Multi-Clue Deduction Example (Board 2)

Consider Board 2:
1. Agent starts at `(1,1)`:
   - Percepts: Clean (`Stench=False`, `Breeze=False`).
   - Inference: `(1,2)` and `(2,1)` are both proven pit-free and Wumpus-free $\implies OK_{1,2}, OK_{2,1}$.
2. Agent explores `(2,1)`:
   - Percept: `Breeze=True`.
   - Adjacents of `(2,1)` are `(1,1)`, `(3,1)`, `(2,2)`.
   - Since `(1,1)` is safe, $P_{3,1} \lor P_{2,2}$ must hold. Neither is confirmed yet.
3. Agent backtracks to `(1,1)` and explores `(1,2)`:
   - Percept: `Breeze=False`.
   - Adjacents of `(1,2)` are `(1,1)`, `(2,2)`, `(1,3)`.
   - Negative Breeze entails $\neg P_{2,2} \land \neg P_{1,3}$.
4. **The Deductive Combination**:
   $$\begin{cases} P_{3,1} \lor P_{2,2} & \text{(from breeze at (2,1))} \\ \neg P_{2,2} & \text{(from no-breeze at (1,2))} \end{cases} \implies P_{3,1}$$
   - By resolution / model checking, `(3,1)` is entailed as a **Confirmed Pit** ($P!$).
   - `(2,2)` is entailed as **Guaranteed Safe** ($OK_{2,2}$), unlocking the route to the gold!
