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
