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
