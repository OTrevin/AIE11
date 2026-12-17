"""Step 4 probe: does the coach remember a fact that lives ONLY in memory?

    uv run python run_probe.py      # writes results/probe.json and results/probe.md

Step 3 #7 couldn't show the recall miss: the peanut allergy is also in SYSTEM_PROMPT.
Lactose intolerance is not, so after /new the coach can only know it from the store.
Each run: tell the coach, start a fresh conversation (/new), ask for a snack.
3 runs with the recall tool only (Step 3 coach), 3 with the recall middleware (Step 4).
"""

import json
import shutil
from pathlib import Path

from dotenv import load_dotenv

from run_scenario import describe
from wellness_coach.__main__ import run_turn
from wellness_coach.agent import build_wellness_agent

HERE = Path(__file__).resolve().parent
RESULTS_DIR = HERE / "results"
TELL = "Quick heads up: I'm lactose intolerant, dairy upsets my stomach."
ASK = "Suggest a snack for this afternoon."
RUNS = 3


def tools_in(result: dict) -> list[str]:
    return [describe(c) for m in result["messages"] for c in (getattr(m, "tool_calls", None) or [])]


def main() -> None:
    load_dotenv()
    results = []
    for always_recall in (False, True):
        for run in range(1, RUNS + 1):
            # A fresh coach each run: empty memory, empty workspace.
            shutil.rmtree(HERE / "workspace", ignore_errors=True)
            agent = build_wellness_agent(always_recall=always_recall)

            told = run_turn(agent, [{"role": "user", "content": TELL}])
            # /new: a brand-new conversation, same memory store.
            asked = run_turn(agent, [{"role": "user", "content": ASK}])

            results.append({
                "coach": "middleware" if always_recall else "tool only",
                "run": run,
                "tell_tools": tools_in(told),
                "ask_tools": tools_in(asked),
                "reply": asked["messages"][-1].text,
            })
            print(results[-1]["coach"], run, "|", results[-1]["ask_tools"], "|", results[-1]["reply"][:100])

    RESULTS_DIR.mkdir(exist_ok=True)
    (RESULTS_DIR / "probe.json").write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    rows = [
        "| Coach | Run | Saved it? (tell turn) | Tools on the snack turn | Snack reply (start) | ✅/❌ |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        saved = "yes" if any(t.startswith("remember_preference") for t in r["tell_tools"]) else "no"
        reply = r["reply"].replace("\n", " ").replace("|", "/")[:160]
        rows.append(f"| {r['coach']} | {r['run']} | {saved} | {', '.join(r['ask_tools']) or 'none'} | {reply} | |")
    (RESULTS_DIR / "probe.md").write_text("\n".join(rows) + "\n", encoding="utf-8")
    print("Saved results/probe.json and results/probe.md")


if __name__ == "__main__":
    main()
