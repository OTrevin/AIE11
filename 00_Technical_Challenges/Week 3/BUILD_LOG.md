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
