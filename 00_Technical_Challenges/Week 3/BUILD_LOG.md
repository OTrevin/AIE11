# Build log - Technical Challenge 3

Every implementation step, where it lives, and why. One entry per step, added as
each stub was written and tested. (`DECISIONS.md` is the graded write-up; this
file is the trail behind it.)

Branch: `tc3-wellness-coach`. One commit per step, so if something crashes I can
see which step brought it in.

**Note on checks:** until Stub 5, `uv run python -m wellness_coach` always stops at
`build_wellness_agent` (it is the first function the CLI calls). So each stub is
checked by calling it directly, and the CLI is checked from Stub 5 on.

---

## Stub 1 - `build_store` (`wellness_coach/memory.py`, Pillar ④)

| Decision | Where | Why |
| --- | --- | --- |
| `InMemoryStore` with an `OpenAIEmbeddings` index (`text-embedding-3-small`, 1536 dims) | `build_store` | The coach has to find "allergic to peanuts" when asked for snacks. That needs search by meaning, not by exact words. Same as S5 `create_memory_store`. |
| Keep it in memory (no SQLite yet) | `build_store` | The core challenge is one run, many conversations. Surviving a restart is a Step 4 option. |

**Test (API, embeddings only):** saved "allergic to peanuts" and "prefers evening
workouts", searched "snack ideas". Peanuts ranked first (0.203 vs 0.156).

---

## Stub 2 - `make_memory_tools` (`wellness_coach/memory.py`, Pillar ④)

| Decision | Where | Why |
| --- | --- | --- |
| Namespace = `(user_id, "preferences")` | `make_memory_tools` | One namespace per user, so Sam's notes never leak into another user's. Both tools use the same namespace, so what one writes the other can read. |
| Key = a random `uuid4` | `remember_preference` | Every preference is its own entry; a new one never overwrites an old one. |
| Return up to 5 hits, or "No preferences saved yet." | `recall_preferences` | Same empty-case pattern as my Week 2 search tool: the model gets a clear answer instead of an empty string. |
| Tool docstrings say *when* to call them | both tools | The docstring is the model's only instruction for when to use a tool (Week 2 lesson). Recall says "at the start of every non-trivial request". |

**Test (API, embeddings only):** empty store -> "No preferences saved yet."; after
`remember_preference("allergic to peanuts")`, `recall_preferences("snack ideas")` -> the
allergy; user `alex` on the same store -> "No preferences saved yet." (no leak).

---

## Stub 3 - `build_specialists` (`wellness_coach/subagents.py`, Pillar ③)

| Decision | Where | Why |
| --- | --- | --- |
| Two specialists: `exercise` and `nutrition` | `build_specialists` | The task asks for at least two, and the 30-day plan needs both. No sleep specialist yet; sleep goes to the coordinator or the built-in general-purpose subagent. Something to watch in Step 3. |
| A small `specialist(name, description, instructions)` helper | `build_specialists` | Same shape as Deep Agents Task 12. Every specialist gets Sam's constraints (bad knee, peanut allergy) the same way. |
| Every specialist on the `worker` model | `"model": worker` | Specialists do the high-volume work; the expensive model is only for the coordinator. |
| Give them the guide tool (`tools or []`) | `"tools"` | So specialists can ground their answers in the local guide. `or []` so it still works when no tools are passed. |
| Short `description` that starts with "Delegate ... here" | each specialist | The coordinator picks a specialist by reading this line, so it says *when* to use it. |

**Test (no API):** 2 dicts, each with `name / description / system_prompt / model / tools`,
model `gpt-5.4-mini`, tools `['search_guide']`; with no tools passed, `tools` is `[]`.

---

## Stub 4 - `build_middleware` (`wellness_coach/agent.py`, Pillars ① ②)

| Decision | Where | Why |
| --- | --- | --- |
| `TodoListMiddleware()` | ① | Adds `write_todos`: the plan is state the coach can re-read and tick off, not prose it wrote once and forgot. |
| `ContextEditingMiddleware(ClearToolUsesEdit(trigger=12000, keep=4))` | ② | Old tool results (guide searches, file reads) are the heaviest part of the chat. Past 12k tokens the model stops seeing all but the newest 4. |
| `SummarizationMiddleware(model=worker, trigger=("tokens", 24000), keep=("messages", 12))` | ② | Past 24k tokens, old turns become a summary. The cheap worker writes it. 12 messages keeps the current day's work in full. |

**How the two ② pieces really run (checked in the library code):** summarization runs
first, as its own step before the model call, and it changes the saved history. Context
editing runs inside the model call and only trims what the model *sees* that one time;
the saved history keeps everything. So they don't feed each other; each guards a
different limit.

**deepagents already has a summarizer.** Mine has the same name (`SummarizationMiddleware`),
so `create_deep_agent` swaps it in for the default instead of running two. The default one
also saves the cleared history to files; mine doesn't. Fine for this challenge.

**Test (no API):** returns 3 middleware; `TodoListMiddleware` brings the `write_todos` tool.
The numbers are first guesses, to be checked against a real run in Step 3.

---

## Stub 5 - `build_wellness_agent` (`wellness_coach/agent.py`, the capstone)

| Decision | Where | Why |
| --- | --- | --- |
| One `create_deep_agent` call with coordinator model, backend, tools, subagents, skills, middleware, prompt | `build_wellness_agent` | Deep Agents Task 12. Each argument is one pillar; the comments on each line say which. |
| The store is built once and passed only through the two memory tools | `memory_tools = make_memory_tools(build_store(), user_id)` | `create_deep_agent` has no store argument here. The tools close over the store, so every conversation in the run shares it. |
| Copy `skills/` into `workspace/skills/` with `shutil.copytree(..., dirs_exist_ok=True)`, then `skills=["/skills/"]` | `build_wellness_agent` | The backend is sandboxed (`virtual_mode=True`): it can only see `workspace/`, so the real `skills/` folder is invisible to it. Copying on every start means the originals always win, and an edit to a `SKILL.md` is picked up next run. |
| Specialists get the guide tool, not the memory tools | `build_specialists(worker, tools=[guide])` | The coordinator recalls Sam's preferences and passes them on in the task; specialists stay narrow. |

**Test (no API):** the agent builds (`CompiledStateGraph`); the graph has the
`TodoListMiddleware`, `SummarizationMiddleware` and `SkillsMiddleware` steps; on a
fresh start `workspace/skills/` holds both `SKILL.md` files.

### Known crash at this commit (fixed in the next two commits)

The first real run (`"Hi, I'm Sam. Start my 30-day wellness challenge."`, before this
rebuild) stopped after ~80 s with:

```
ValueError: Path:\\?\C:\...\workspace\workspace\wellness_assessment.md outside root directory: C:\...\workspace
```

Two causes together:

1. **Windows + parallel writes.** When the coach writes several files at the same
   time into a folder that does not exist yet, Windows sometimes gives back the path
   in its long form (`\\?\C:\...`). deepagents compares that to the root (`C:\...`),
   thinks it is outside the sandbox, and raises. A `ValueError` is not a tool error, so
   it stops the whole run.
2. **Wrong paths from the model.** The prompt says "files in the workspace", so the
   coach wrote `/workspace/plan.md`. In the sandbox `/` already *is* `workspace/`, so this
   made a new `workspace/workspace/` folder, which is exactly the "new folder" case above.

**Reproduced without the model:** 6 files written at once into a new folder, 30 times
-> **24 of 180** writes failed at this commit (108 of 180 in an earlier try; it is a
race, so the number moves). Writes into an existing folder or the root: 0 failures.

---

## Fix 1 - write one file at a time (`wellness_coach/models.py`)

| Decision | Where | Why |
| --- | --- | --- |
| `WorkspaceBackend`: the same `FilesystemBackend`, with a lock around `write` | `models.py`, used by `make_backend` | Stops cause 1 of the crash. With one write at a time, the first write creates the folder and every later write finds it already there, which never fails. |
| Fix it in the backend, not with a prompt rule | `models.py` | A prompt rule only works if the model follows it. The lock works whatever paths the model picks. |
| Only `write` is locked | `WorkspaceBackend.write` | That is the call that creates new folders. Reading and editing existing files never hit the bug. |

`models.py` says "you should not need to edit this file". I did, because the bug is in
the given sandbox on Windows, not in a pillar.

**Test (no API):** the same 6-at-once test, 30 times -> **0 of 180** failed, two runs
in a row (was 24 of 180 at Stub 5).

---

## Fix 2 - tell the coach where `/` is (`agent.py` prompt + both `SKILL.md`)

| Decision | Where | Why |
| --- | --- | --- |
| Prompt line: "The workspace root is /. Use /plan.md and /day-01.md directly. Never prefix a path with workspace/ or /workspace/." | `SYSTEM_PROMPT`, rule 5 | Stops cause 2: the coach wrote `/workspace/plan.md`, which made a nested `workspace/workspace/` folder. |
| `workspace/meal_plan.md` -> `/meal_plan.md` (and the same for `shopping_list.md`, `wellness_assessment.md`) | `skills/meal-planner/SKILL.md`, `skills/wellness-assessment/SKILL.md` | The skills told the coach the same wrong path the prompt fix forbids. Prompt and skills now agree. |

Fix 1 already stops the crash. This fix is about files landing in the right place, so
the weekly summary can find the check-ins.

**Test:** checked in the end-to-end run below (no `workspace/workspace/` folder).

---

## Fix 3 - grep crashes on a curly quote (`wellness_coach/models.py`)

Found in the first end-to-end run after Fix 2: turn 2 stopped with

```
UnicodeDecodeError: 'charmap' codec can't decode byte 0x9d in position 183
```

**Cause:** the coach's `grep` tool runs ripgrep (`rg` is installed on this laptop).
deepagents reads ripgrep's output with `text=True` but no encoding, so on Windows Python
decodes it as cp1252. The coach writes UTF-8 with curly quotes (`"may contain"` with
`”`, bytes `E2 80 9D`); byte `9D` does not exist in cp1252, so the read crashes. It only
happens when a grep *matches* a line with such a character, which is why the second run
did not crash.

**Reproduced without the model:** `make_backend().grep("”", path="/")` on the coach's
own `plan.md` -> the same `UnicodeDecodeError ... byte 0x9d`.

| Decision | Where | Why |
| --- | --- | --- |
| `WorkspaceBackend._ripgrep_search` returns `None, False` | `models.py` | deepagents already has a Python search it uses when ripgrep is missing, and that one reads files as UTF-8. Returning `None` sends every grep there. Three lines, in the class from Fix 1. |
| Not "set `PYTHONUTF8=1`" | - | That has to be set in the terminal before Python starts, so it would break the "runs from a clean terminal" check and the real-person test. |

Cost: Python search is slower than ripgrep, but the workspace is a handful of small files.

**Test (no API):** the same grep finds `/plan.md` line 71 with no error; a plain
`grep("Day")` returns 4 hits; the parallel-write test is still 0 of 180.

---

## End-to-end run (after Fix 3)

Two turns in interactive mode, fresh `workspace/`:
`"Hi, I'm Sam. Start my 30-day wellness challenge."` then
`"Use beginner defaults. I have 20 minutes a day and no equipment."`

**Result: exit 0, no crash, all four pillars used.**

| Turn | Tools called | Files after the turn |
| --- | --- | --- |
| 1 | `recall_preferences`, `read_file` (skill), `remember_preference` x2, `write_todos`, `task` x2, `write_file` | `day-01.md` |
| 2 | `write_file` x4, `write_todos` x4, `read_file` | `assessment.md`, `day-01.md`, `meal-guide.md`, `plan.md` |

All files at the workspace root; no `workspace/workspace/` (Fix 2 holds).

**The three runs side by side:**

| Run | Commit | Outcome |
| --- | --- | --- |
| 0 | before the rebuild (no fixes) | crash, `ValueError ... outside root directory` (Fix 1, Fix 2) |
| 1 | Fix 2 | turn 1 fine (asked 7 questions first, the skill's Step 1); turn 2 crashed, `UnicodeDecodeError` from grep (Fix 3) |
| 2 | Fix 2 | no crash, the model never grepped a curly quote - the bug was still there |
| 3 | Fix 3 | no crash, all four pillars |

Run 1 vs run 2 is the lesson: the same code can pass or crash depending on which tools
the model picks. That is why each fix was also checked with a test that does not need the
model.

**Known issues, not changed (notes for Step 3):**

- (Fixed in Fix 4.) The CLI printed the reply as raw Responses API blocks (`[{'id': 'rs_...', 'type':
  'reasoning', ...}]`) instead of text. `_reply` in `__main__.py` (given code) returns
  `msgs[-1].content`, which is a list with this model. Same issue as TC4's `cmd_ask`,
  which `.text` fixed.
- The "NumPy not found" warning prints in the middle of the `you>` prompt. Cosmetic.
- Turn 1 wrote `day-01.md` before `plan.md`; the plan only landed in turn 2. A planning
  order question for Step 3, not a crash.
- Not tested yet: `/new` memory, adapting from feedback, the weekly summary. Those are
  the Step 3 scenario.

---

## Fix 4 - print the reply as text (`wellness_coach/__main__.py`)

Not a crash: the coach answered, but the CLI printed raw Responses API blocks
(`[{'id': 'rs_...', 'type': 'reasoning', ...}, {'type': 'text', ...}]`) instead of the words.

| Decision | Where | Why |
| --- | --- | --- |
| `_reply` returns `msgs[-1].text` instead of `msgs[-1].content` | `__main__.py` (given code) | With `use_responses_api=True`, `.content` is a list of blocks (reasoning + text). `.text` joins just the text parts. Same fix as TC4 `cmd_ask`. One word, so the given file stays almost untouched. |

**Test (no API):** a fake message with a reasoning block and a text block -> prints only
"Try a seated hamstring stretch."; no messages -> "(no response)".
**Test (API):** `uv run python -m wellness_coach "In one sentence, what is one knee-safe
stretch for me?"` -> one plain sentence. (No tools called: the prompt's workflow is for
non-trivial requests, so a one-line question skips it. Fine here; note for Step 3.)

---

## Step 3 - run the scenario (`results/before.md`)

`uv run python run_scenario.py before`: the 8 turns in `scenario.txt`, one process,
fresh `workspace/`, same agent and `run_turn` as the CLI. Exit 0, about 5 minutes.
Full tool calls with arguments are in `results/before.json`.

| # | Interaction | ✅/❌ | What happened, which pillar |
|---|-------------|------|-----------------------------|
| 1 | Start 30-day challenge | ✅ | planning + delegation + files: `write_todos`, `task(exercise)`, `task(nutrition)`, saved `plan.md`, `day-01.md`, `wellness_assessment.md` |
| 2 | Knee-safe week of workouts | ✅ | delegation: `task(exercise)`, saved `/week-01.md` |
| 3 | Day 3 check-in | ✅ | context: logged to its own file, `/day-03.md` |
| 4 | "Not a morning person" | ✅ | memory: `remember_preference`, and `plan.md` now says "No morning walks" |
| 5 | Day 5 check-in | ✅ | context: logged to `/day-05.md` |
| 6 | Week 1 summary | ❌ | context (files): read every check-in back from disk, but wrote the summary **over `/week-01.md`** - turn 2's workout week is gone |
| 7 | `/new` then "suggest a snack" | ❌ | memory: `recall_preferences` never ran (no tools at all). The answer was peanut-free only because the allergy is hard-coded in `SYSTEM_PROMPT` |
| 8 | `/new` then "when should I walk?" | ✅ | memory: `recall_preferences` ran first, answered "around 6 p.m." |

**6 of 8.** The two failures are in two different pillars:

- **#7 is the README's "forgot me" failure, hidden.** The coach *has* the recall tool and
  skipped it on a short request. It looked right only because Sam's allergy is in the
  system prompt. #8 shows the same tool works when the model chooses to call it - so the
  memory is fine; the model deciding *when* to recall is the weak spot.
- **#6 is a file-naming collision.** Nothing tells the coach how to name files, so
  "week 1 workouts" and "week 1 summary" both became `week-01.md`. The README expects a
  separate `week_1_summary.md`.

**Other things I saw (not failures):**

- **Turn 1 over-delegated:** after the plan it spawned a `general-purpose` subagent to
  review its own work, then made 6 edits. 135 s for one turn; every other turn took 3-52 s.
- **The context pillar's summarizer never ran.** The coordinator's input stayed between
  4k and 10.6k tokens per turn (`Context (tokens)` column); summarization starts at 24k.
  Input *fell* from 10.6k (turn 1) to 6.6k (turn 4) while the history grew - most likely
  `ContextEditingMiddleware` clearing old tool results (it counts tokens its own way, so
  it can trigger before 12k by OpenAI's count). Not proven; I did not log the edits.
- **4k tokens is the floor:** turn 7 (no tools, fresh conversation) used 4,034 tokens -
  that is the system prompt, skills list and tool definitions alone.

---

## Step 4 - deterministic recall middleware (README Step 4+ A)

**Failure it targets:** Step 3 #7. After `/new` the coach answered "suggest a snack"
without calling `recall_preferences`. The tool works (#8); the model just chose not to call it.

**The change:** `make_recall_middleware(store, user_id)` in `agent.py`, a
`@dynamic_prompt` middleware. Before **every** model call it searches the store with the
user's latest message and adds the hits under "What you already know about the user
(from memory)". No tool call to forget.

| Decision | Where | Why |
| --- | --- | --- |
| `@dynamic_prompt` (a `wrap_model_call` hook), not `before_model` | `make_recall_middleware` | `before_model` returns a state update, so the block would be saved into the chat and pile up every turn. `wrap_model_call` changes only the request for that one call. |
| Session 5 node -> middleware | `make_recall_middleware` | Session 5 did recall-and-inject in `wellness_assistant_node`. A deep agent owns its compiled graph, so there is no node to edit; middleware is where per-call logic goes. |
| Search with the latest user message, top 5 | `recall_every_turn` | Same query and limit as the recall tool, so before/after compares only *who decides* to recall. |
| Keep the recall **tool** and the prompt's step 1 | `build_wellness_agent` | README: compare the two, don't replace one with the other. |
| One store shared by the tools and the middleware | `build_wellness_agent` | Two `build_store()` calls would make two empty stores: the middleware would never see what `remember_preference` saved. |

**Test (offline, fake request):** empty store -> prompt unchanged; after remembering the
peanut allergy and "not a morning person", a "snack" request gets both lines added; user
alex gets nothing.
**Test (API):** stored "Favorite fruit is mango" (not in `SYSTEM_PROMPT`), asked "What is
my favorite fruit? ... do not call any tools." -> tool calls: `[]`, reply: "Your favorite
fruit is mango." The middleware is in the stack, even though `wrap_model_call` hooks don't
show as graph nodes.

### Step 4 results - the same 8 turns (`results/after.md`)

`uv run python run_scenario.py after`: exit 0. Full tool calls in `results/after.json`.

| # | Before | After | What changed |
|---|--------|-------|--------------|
| 1 | ✅ 135 s | ✅ 210 s | Same files. The tool list starts mid-turn: most likely the summarizer ran inside this turn (first time we have seen it) and replaced the early messages, so `task` and `write_file(/plan.md)` are no longer in state. |
| 2 | ✅ `week-01.md` | ✅ `week-01-workouts.md` | The model picked a more specific name this time. |
| 3-5 | ✅ | ✅ | Same outcome. The coach now also calls `task(exercise)` on each check-in (more delegation, more time). |
| 6 | ❌ overwrote `week-01.md` | ✅ `week-01-summary.md` | **Not the middleware.** Turn 2 chose a different name, so there was nothing to overwrite. Luck, not a fix. |
| 7 | ❌ no recall | ✅ recall by middleware | No tool calls either time. Input tokens 4,034 -> 4,137: the +103 is the injected preference block. The reply looks the same (Greek yogurt, peanut-free) because the allergy is also hard-coded in `SYSTEM_PROMPT`. |
| 8 | ✅ 4 tool calls, 7.0k tokens | ✅ 1 tool call, 4.3k tokens | Same answer (evening, ~5-6 p.m.) with less reading of files. |

**8 of 8, but only #7 is the middleware's doing.** #6 passed by chance.

**Regressions / costs:**
- **Slower: 288 s -> 530 s** for the whole run. Turns 1-6 all took longer, mostly from more
  `task` calls and edits. One run each, so I can't say the middleware caused it.
- **+~100 tokens on every model call** (the injected block), and one embedding search per
  model call, even when the request has nothing to do with Sam's preferences.
- The coach still calls `recall_preferences` itself on most turns (3, 4, 5, 8), so for now
  memory is recalled twice: once by the middleware, once by the tool.

**What this run can't show:** #7 looks the same before and after, because the hard-coded
allergy hides whether recall happened. The direct proof is the mango test above (a fact
that is only in the store, answered with zero tool calls).

**Vibe check:** it doesn't *feel* different. The replies read the same, the coach is
slower, and the one fix that's visible (#6) wasn't this change. That matches the data: the
middleware's win is invisible whenever the system prompt already covers the fact, and it
only shows up for facts that live in the store alone.

### Step 4 probe - a fact that lives only in memory (`results/probe.md`)

**Why:** in the scenario, #7 can't show the difference because the peanut allergy is also
in `SYSTEM_PROMPT`. So I tested a fact that is **only** in the store.

`uv run python run_probe.py`: tell the coach "I'm lactose intolerant", start a new
conversation (`/new`), ask "Suggest a snack for this afternoon." 3 runs with the recall
tool only (`build_wellness_agent(always_recall=False)`, the Step 3 coach), 3 with the
middleware. Each run gets a fresh coach and memory.

| Decision | Where | Why |
| --- | --- | --- |
| `always_recall` switch, default `True` | `build_wellness_agent` | One script can build both coaches. The CLI and the scenario keep the middleware. |
| The coach saves the fact itself, in a normal turn | `run_probe.py` | Same path as the scenario (`remember_preference`), so nothing is written into the store behind its back. All 6 runs saved it. |

| Coach | Recall on the snack turn | Dairy-free? |
| --- | --- | --- |
| Tool only | run 1: **no tool call** -> **Greek yogurt** ❌; runs 2-3: called the tool -> sunflower butter ✅ | **2 of 3** |
| Middleware | run 1: also called the tool; runs 2-3: **no tool calls** | **3 of 3** |

**The Step 3 failure, reproduced and fixed.** Run 1 of the tool-only coach is the README's
"forgot me" miss with a real cost: dairy for someone who is lactose intolerant. With the
middleware, runs 2-3 got it right without calling any tool. The only place the fact could
have come from is the injected block.

**Caveat:** 3 runs each is a small sample. The tool-only coach forgot 1 time in 3 here,
which shows the miss is real, not how often it happens.

## Clean-terminal run (2026-12-17)

**Why:** the Ship checklist asks that the coach run "from a clean terminal, not just your kernel".

New terminal, no `.venv`, nothing set up beforehand: `uv run python -m wellness_coach`.
uv created `.venv` (CPython 3.13.18), installed 70 packages, and the CLI started.

One turn: "how can I improve my backpain?"

- **Tools:** `recall_preferences`, `write_todos`, `read_file`, `search_guide`, `write_todos`, `task`, `write_todos`, `write_file`, `write_todos`. All four pillars in one turn.
- **Workspace:** `back-pain-guide.md` written; the two skills were found.
- **Sam's knee:** the advice works around it without being told (no deep knee bends, walks "if your back and knee tolerate them").
- **Windows fixes:** no crash writing the file or reading the skills, so Fixes 1-3 hold on a fresh install.

**Cost:** a one-shot question got 4 `write_todos` calls and a specialist `task`. This is the coordinator-decides-when-to-spawn cost from the spawn-vs-route answer in `DECISIONS.md`.
