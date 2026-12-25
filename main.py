"""Wumpus World Game Runner.

Provides a CLI-based interface to run the Wumpus World simulation.
Displays the 4x4 grid, agent state, percepts, knowledge base status,
reasoning log, and supports Step, Auto-run, Pause, Reset, and Debug views.

Usage:
    python main.py                  # Interactive CLI
    python main.py --board 1 --auto # Automatic run on Board 1
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import Optional

from agent import WumpusAgent
from environment import WumpusEnvironment
from knowledge_base import WumpusKnowledgeBase

DIR_SYMBOLS: dict[str, str] = {
    "RIGHT": ">",
    "UP": "^",
    "LEFT": "<",
    "DOWN": "v",
}

# Predefined deterministic boards for demonstration
PREDEFINED_BOARDS: dict[str, dict] = {
    "1": {
        "name": "Board 1 (Standard Textbook Layout)",
        "wumpus_pos": (1, 3),
        "gold_pos": (2, 3),
        "pits": [(3, 1), (3, 3), (4, 4)],
        "description": "Textbook layout (Russell & Norvig Fig 7.2). Safe exploration, gold at (2,3), safe climb out.",
    },
    "2": {
        "name": "Board 2 (Multi-Clue Deduction)",
        "wumpus_pos": (1, 3),
        "gold_pos": (3, 2),
        "pits": [(3, 1)],
        "description": "Breeze at (2,1) + clean at (1,2) entails confirmed pit at (3,1), unlocking safe path via (2,2).",
    },
    "3": {
        "name": "Board 3 (No Safe Move Left)",
        "wumpus_pos": (2, 1),
        "gold_pos": (4, 4),
        "pits": [(1, 2)],
        "description": "Breeze and Stench both present at (1,1). No safe moves exist; agent retreats safely and climbs.",
    },
}


class GameRunner:
    """Orchestrates Environment, KnowledgeBase, and Agent for simulation."""

    def __init__(self, board_id: str = "1", show_debug: bool = False) -> None:
        self.board_id: str = board_id
        self.show_debug: bool = show_debug
        self.step_count: int = 0
        self.last_action: str = "None (Game Start)"
        self.env: WumpusEnvironment
        self.kb: WumpusKnowledgeBase
        self.agent: WumpusAgent
        self.last_percepts: dict[str, bool]
        self.reset(board_id)

    def reset(self, board_id: Optional[str] = None) -> None:
        """Reset the simulation environment and agent."""
        if board_id is not None:
            self.board_id = board_id

        board_cfg = PREDEFINED_BOARDS.get(self.board_id)
        if board_cfg:
            self.env = WumpusEnvironment(
                grid_size=4,
                wumpus_pos=board_cfg["wumpus_pos"],
                gold_pos=board_cfg["gold_pos"],
                pits=board_cfg["pits"],
            )
        else:
            self.env = WumpusEnvironment(grid_size=4)

        self.kb = WumpusKnowledgeBase(grid_size=4)
        self.agent = WumpusAgent(self.kb, start_pos=(1, 1), start_dir="RIGHT")
        self.last_percepts = self.env.get_percepts()
        self.step_count = 0
        self.last_action = "None (Game Start)"

    def step(self) -> bool:
        """Execute a single agent decision cycle. Return False if game over."""
        if self.env.game_over:
            return False

        action = self.agent.select_action(
            self.last_percepts,
            self.env.agent_pos,
            self.env.agent_dir,
        )
        self.last_action = action
        self.last_percepts = self.env.step(action)
        self.step_count += 1
        return not self.env.game_over

    def render(self) -> None:
        """Render the 4x4 board, status panel, and recent reasoning log."""
        b_name = PREDEFINED_BOARDS.get(self.board_id, {}).get("name", f"Custom/Random ({self.board_id})")
        print("\n" + "=" * 65)
        print(f" WUMPUS WORLD SIMULATION | {b_name}")
        print("=" * 65)

        # Status Line
        status_str = "IN PROGRESS"
        if self.env.game_over:
            status_str = "GAME WON!" if self.env.won else "GAME OVER (LOST)"

        print(
            f"Step: {self.step_count:2d} | Action: {self.last_action:<10} | "
            f"Score: {self.env.score:5d} | Status: {status_str}"
        )
        print(
            f"Agent Pos: {self.env.agent_pos} | Facing: {self.env.agent_dir:<5} | "
            f"Arrow: {'Yes' if self.env.has_arrow else 'No '} | "
            f"Gold Collected: {'Yes' if self.env.has_gold else 'No '}"
        )

        active_percepts = [k for k, v in self.last_percepts.items() if v]
        percepts_str = ", ".join(active_percepts) if active_percepts else "None"
        print(f"Percepts: [{percepts_str}]")
        print("-" * 65)

        # Render 4x4 Grid from row 4 (top) down to row 1 (bottom)
        print("  GRID VIEW (Agent Knowledge):" + (" [DEBUG: Hidden Board Shown]" if self.show_debug else ""))
        print("  +" + "------------+" * 4)

        for r in range(4, 0, -1):
            row_str = f"{r} |"
            for c in range(1, 5):
                cell = (c, r)
                # Left side: Agent symbol or blank
                if cell == self.env.agent_pos:
                    agent_sym = f"A{DIR_SYMBOLS[self.env.agent_dir]}"
                else:
                    agent_sym = "  "

                # Center: Knowledge status
                if cell in self.kb.visited:
                    kb_status = "Vis"
                elif cell in self.kb.confirmed_pits:
                    kb_status = "P! "
                elif cell in self.kb.confirmed_wumpus:
                    kb_status = "W! "
                elif cell in self.kb.safe:
                    kb_status = "OK "
                elif cell in self.kb.possible_pits and cell in self.kb.possible_wumpus:
                    kb_status = "?P?W"
                elif cell in self.kb.possible_pits:
                    kb_status = "?P "
                elif cell in self.kb.possible_wumpus:
                    kb_status = "?W "
                else:
                    kb_status = " ? "

                # Right side: Debug ground truth (if enabled)
                dbg_str = ""
                if self.show_debug:
                    dbg_items = []
                    if cell == self.env.wumpus_pos:
                        dbg_items.append("W" if self.env.wumpus_alive else "w")
                    if cell in self.env.pits:
                        dbg_items.append("P")
                    if cell == self.env.gold_pos and not self.env.has_gold:
                        dbg_items.append("G")
                    dbg_str = f"[{''.join(dbg_items):<2}]" if dbg_items else "    "

                cell_str = f"{agent_sym} {kb_status:<4}{dbg_str}"
                row_str += f"{cell_str[:12]:<12}|"

            print(row_str)
            print("  +" + "------------+" * 4)

        print("       1            2            3            4      (Col)")
        print("\nLegend: A>=Agent | Vis=Visited | OK=Guaranteed Safe | P!=Pit | W!=Wumpus | ?=Unknown")

        # Knowledge Base Summary
        print("-" * 65)
        print(f"Safe Cells: {sorted(list(self.kb.safe))}")
        print(f"Confirmed Pits: {sorted(list(self.kb.confirmed_pits))} | Confirmed Wumpus: {sorted(list(self.kb.confirmed_wumpus))}")
        print(f"Possible Pits: {sorted(list(self.kb.possible_pits))} | Possible Wumpus: {sorted(list(self.kb.possible_wumpus))}")

        # Recent Reasoning Log
        print("-" * 65)
        print("REASONING LOG (Recent Deductions):")
        recent_logs = self.kb.reasoning_log[-5:]
        for log in recent_logs:
            print(f" > {log}")
        print("=" * 65)

    def interactive_loop(self) -> None:
        """Run interactive CLI controller loop."""
        auto_running = False

        while True:
            self.render()

            if self.env.game_over:
                print(f"\nGame Over! Final Score: {self.env.score} (Result: {'WON' if self.env.won else 'LOST'})")
                choice = input("\n[r] Reset | [b] Select Board | [d] Toggle Debug | [q] Quit > ").strip().lower()
                if choice == "r":
                    self.reset()
                elif choice == "b":
                    self._prompt_board_select()
                elif choice == "d":
                    self.show_debug = not self.show_debug
                elif choice == "q":
                    print("Exiting. Goodbye!")
                    break
                continue

            if auto_running:
                time.sleep(0.3)
                if not self.step():
                    auto_running = False
                continue

            choice = input("\n[s] Step | [a] Auto Run | [r] Reset | [b] Board | [d] Debug | [q] Quit > ").strip().lower()

            if choice == "s" or choice == "":
                self.step()
            elif choice == "a":
                auto_running = True
            elif choice == "r":
                self.reset()
            elif choice == "b":
                self._prompt_board_select()
            elif choice == "d":
                self.show_debug = not self.show_debug
            elif choice == "q":
                print("Exiting.")
                break

    def _prompt_board_select(self) -> None:
        """Menu for board selection."""
        print("\nSelect a Board:")
        for bid, info in PREDEFINED_BOARDS.items():
            print(f"  [{bid}] {info['name']}: {info['description']}")
        print("  [rand] Random Board")
        b_choice = input("Enter choice (1/2/3/rand) > ").strip()
        if b_choice in PREDEFINED_BOARDS or b_choice == "rand":
            self.reset(b_choice)


def main() -> None:
    """CLI entrypoint with argument parsing."""
    parser = argparse.ArgumentParser(description="Wumpus World AI Simulation Runner")
    parser.add_argument("--board", choices=["1", "2", "3", "rand"], default="1", help="Board selection")
    parser.add_argument("--auto", action="store_true", help="Run automatically until game over")
    parser.add_argument("--debug", action="store_true", help="Display hidden board items")
    parser.add_argument("--max-steps", type=int, default=50, help="Maximum steps for automatic run")
    parser.add_argument("--speed", type=float, default=0.1, help="Delay between steps in auto mode")

    args = parser.parse_args()

    runner = GameRunner(board_id=args.board, show_debug=args.debug)

    if args.auto:
        runner.render()
        while not runner.env.game_over and runner.step_count < args.max_steps:
            runner.step()
            runner.render()
            time.sleep(args.speed)
        print(f"\nFinal Result: {'WON' if runner.env.won else 'LOST'}, Score: {runner.env.score}")
    else:
        runner.interactive_loop()


if __name__ == "__main__":
    main()
