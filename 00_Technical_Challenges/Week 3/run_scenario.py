"""Run every turn in scenario.txt through the coach, in one run, and save what came back.

    uv run python run_scenario.py before    # writes results/before.json and results/before.md
    uv run python run_scenario.py after     # same turns, after my Step 4 change

It uses the same agent and the same run_turn as `python -m wellness_coach`, so it is
the CLI's interactive mode with the typing done for me. /new works the same way: a fresh
conversation, same memory store.

The .md file is a table to grade: fill in the last two columns yourself.
The .json file keeps every reply and every tool call with its arguments, to read when a row fails.
"""

import json
import shutil
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

from wellness_coach.__main__ import run_turn
from wellness_coach.agent import build_wellness_agent

HERE = Path(__file__).resolve().parent
SCENARIO_FILE = HERE / "scenario.txt"
RESULTS_DIR = HERE / "results"
WORKSPACE = HERE / "workspace"


def load_turns() -> list[str]:
    """One turn per line; blank lines and # comments are skipped."""
    lines = SCENARIO_FILE.read_text(encoding="utf-8").splitlines()
    return [line.strip() for line in lines if line.strip() and not line.startswith("#")]


def describe(call: dict) -> str:
    """A tool call as one short label, e.g. task(exercise) or write_file(/plan.md)."""
    args = call["args"]
    detail = args.get("subagent_type") or args.get("file_path") or args.get("preference") or args.get("query")
    return f"{call['name']}({detail})" if detail else call["name"]


def to_markdown(results: list[dict]) -> str:
    """One row per turn, with what the coach did and blank columns for my verdict."""
    rows = [
        "| # | Turn | Tools called | Files written | Context (tokens) | Reply (start) | ✅/❌ | What happened, which pillar |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(results, start=1):
        tools = ", ".join(r["tools"]) or "none"
        files = ", ".join(r["files_written"]) or "none"
        reply = r["reply"].replace("\n", " ").replace("|", "/")[:120]
        rows.append(f"| {i} | {r['turn']} | {tools} | {files} | {r['context_tokens']} | {reply} | | |")
    files_on_disk = sorted(str(p.relative_to(WORKSPACE)) for p in WORKSPACE.rglob("*") if p.is_file())
    return "\n".join(rows) + "\n\nWorkspace at the end: " + ", ".join(files_on_disk) + "\n"


def main() -> None:
    label = sys.argv[1] if len(sys.argv) > 1 else "run"
    load_dotenv()

    # Start from an empty workspace, so every file in the results came from this run.
    shutil.rmtree(WORKSPACE, ignore_errors=True)
    agent = build_wellness_agent()

    results = []
    messages: list = []
    seen_ids: set = set()
    after_new = False
    for i, turn in enumerate(load_turns(), start=1):
        if turn == "/new":
            messages = []
            after_new = True
            print(f"[{i}] /new")
            continue

        print(f"[{i}] {turn}")
        started = time.time()
        messages.append({"role": "user", "content": turn})
        result = run_turn(agent, messages)
        messages = list(result["messages"])

        # Only the messages this turn added (the history is carried from earlier turns).
        new_messages = [m for m in messages if m.id not in seen_ids]
        seen_ids.update(m.id for m in messages)
        calls = [call for m in new_messages for call in (getattr(m, "tool_calls", None) or [])]
        model_calls = [m for m in new_messages if getattr(m, "usage_metadata", None)]

        results.append({
            # Mark the first turn of a fresh conversation, so the memory probes stand out.
            "turn": f"(/new) {turn}" if after_new else turn,
            "tools": [describe(call) for call in calls],
            "files_written": [call["args"]["file_path"] for call in calls if call["name"] in ("write_file", "edit_file")],
            # How full the coordinator's window was on its last model call this turn (the context pillar).
            "context_tokens": model_calls[-1].usage_metadata["input_tokens"] if model_calls else 0,
            "seconds": round(time.time() - started),
            "reply": messages[-1].text,
            "tool_calls": calls,
        })
        after_new = False

    RESULTS_DIR.mkdir(exist_ok=True)
    json_path = RESULTS_DIR / f"{label}.json"
    md_path = RESULTS_DIR / f"{label}.md"
    json_path.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    md_path.write_text(to_markdown(results), encoding="utf-8")
    print(f"Saved {json_path.relative_to(HERE)} and {md_path.relative_to(HERE)}")


if __name__ == "__main__":
    main()
