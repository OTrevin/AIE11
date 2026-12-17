"""Pillars ①②  + the capstone assembly.  ✏️ YOURS TO WRITE.

This is Deep Agents Task 12 - the one ``create_deep_agent`` call that wires all
four pillars together into the Pocket Wellness Coach:

    ① Planning            -> TodoListMiddleware (the write_todos tool)
    ② Context management  -> the filesystem backend (given, in models.py)
                             + SummarizationMiddleware + ContextEditingMiddleware
    ③ Delegation          -> subagents (subagents.py)
    ④ Memory              -> the store's two tools (memory.py)

    ...plus skills (the shipped skills/ library) and a local guide tool + web
    search as the two grounding sources.

Two functions:

    build_middleware(worker)              -> Pillars ① and ②
    build_wellness_agent(user_id=...)     -> the whole coach

Reference: Deep Agents notebook, Task 2 (TodoListMiddleware), Task 6
(Summarization + ContextEditing), and Task 12 (the complete agent).
"""

from __future__ import annotations

import shutil
from pathlib import Path

from deepagents import create_deep_agent
from langchain.agents.middleware import (
    ClearToolUsesEdit,
    ContextEditingMiddleware,
    ModelRequest,
    SummarizationMiddleware,
    TodoListMiddleware,
    dynamic_prompt,
)

from .knowledge import make_guide_tool
from .memory import build_store, make_memory_tools
from .models import coordinator_model, make_backend, worker_model
from .subagents import build_specialists

SKILLS_DIR = str((Path(__file__).parent.parent / "skills").absolute())

SYSTEM_PROMPT = """You are the Pocket Wellness Coach - a deep agent running a \
30-Day Wellness Challenge for the user.

WORKFLOW for any non-trivial request:
1. recall_preferences to load what you already know about the user.
2. write_todos to lay out the steps, and keep it updated as you work.
3. Delegate domain work to your specialists via the task tool instead of doing
   it all yourself.
4. Follow a skill's SKILL.md when the request matches one.
5. Offload long outputs - the 30-day plan, each daily check-in, the weekly
   report - to their own files in the workspace so the chat stays focused.
   The workspace root is /. Use /plan.md and /day-01.md directly. Never
   prefix a path with workspace/ or /workspace/.
6. remember_preference whenever the user shares a durable goal, constraint,
   injury, allergy, or preference.
7. Finish with a short summary and the list of files you wrote.

The user is Sam, who has a bad knee (no high-impact work) and a peanut allergy."""


def build_middleware(worker) -> list:
    """Return the middleware stack - Pillars ① (planning) and ② (context).

    Args:
        worker: the cheap model, used to run summarization so recaps are cheap.

    Returns:
        A list containing, at minimum:

        - a ``TodoListMiddleware()`` - Pillar ①, adds the ``write_todos`` tool so
          the coach plans the 30 days instead of improvising;
        - a ``SummarizationMiddleware(model=worker, trigger=..., keep=...)`` -
          Pillar ②, recaps old turns once history gets long;
        - (recommended) a ``ContextEditingMiddleware(edits=[ClearToolUsesEdit(
          ...)])`` - clears the heavy bodies of old tool results.

    Hint:
        A 30-day, multi-step, many-tool run is exactly what overflows a plain
        loop. Copy the stack from Deep Agents Task 6 and pick your own
        ``trigger`` / ``keep`` numbers - then justify them in DECISIONS.md.
    """
    return [
        # ① Planning: gives the coach write_todos, so it tracks the 30 days.
        TodoListMiddleware(),
        # ② Context: once the chat passes 12k tokens, hide old tool results
        #    from the model (keeps the newest 4).
        ContextEditingMiddleware(edits=[ClearToolUsesEdit(trigger=12000, keep=4)]),
        # ② Context: once the chat passes 24k tokens, the cheap worker model
        #    summarizes old turns (keeps the newest 12 messages).
        SummarizationMiddleware(
            model=worker, trigger=("tokens", 24000), keep=("messages", 12)
        ),
    ]


def make_recall_middleware(store, user_id: str):
    """Step 4: recall Sam's preferences before EVERY model call (the Session 5 pattern).

    In Step 3 the coach had the recall tool but skipped it after /new (the snack
    miss). This middleware does the recall itself, so there is no tool call to forget.
    Session 5 did this in a graph node; a deep agent owns its graph, so here it is
    a dynamic-prompt middleware instead.
    """
    namespace = (user_id, "preferences")

    @dynamic_prompt
    def recall_every_turn(request: ModelRequest) -> str:
        # Search with the user's latest message, same as the recall tool does.
        question = next(m for m in reversed(request.messages) if m.type == "human")
        hits = store.search(namespace, query=question.text, limit=5)
        if not hits:
            return request.system_prompt
        known = "\n".join(f"- {hit.value['text']}" for hit in hits)
        # Only this model call sees the block; it is not saved in the chat history.
        return f"{request.system_prompt}\n\nWhat you already know about the user (from memory):\n{known}"

    return recall_every_turn


def build_wellness_agent(user_id: str = "sam", always_recall: bool = True):
    """Assemble the complete Wellness Deep Agent - all four pillars in one call.

    Wire together the pieces the other modules give you and hand them to
    ``create_deep_agent``:

        - ``model``       = ``coordinator_model()``
        - ``backend``     = ``make_backend()``          (Pillar ②, given)
        - ``tools``       = the guide tool (``make_guide_tool()``), optional web
                            search, and the two memory tools
                            (``make_memory_tools(build_store(), user_id)``) - Pillar ④
        - ``subagents``   = ``build_specialists(worker_model(), tools=...)`` - Pillar ③
        - ``skills``      = ``[SKILLS_DIR]``
        - ``middleware``  = ``build_middleware(worker_model())`` - Pillars ①②
        - ``system_prompt`` = ``SYSTEM_PROMPT``

    Args:
        user_id: whose long-term memory this coach reads and writes.
        always_recall: Step 4 switch. False builds the Step 3 coach (recall tool only),
            so run_probe.py can compare the two.

    Returns:
        The compiled deep agent (call ``.invoke({"messages": [...]})`` on it).

    Hint:
        This is Deep Agents Task 12. ``from deepagents import create_deep_agent``.
        The store is NOT a ``create_deep_agent`` argument - it reaches the agent
        only through the two memory tools that close over it, so build the store
        once here and pass its tools in ``tools=``.
    """
    worker = worker_model()
    guide = make_guide_tool()

    # Pillar ④: build the store once; the two tools and the Step 4 recall middleware share it.
    store = build_store()
    memory_tools = make_memory_tools(store, user_id)

    # Pillars ①②, plus Step 4: recall Sam's preferences before every model call.
    middleware = build_middleware(worker)
    if always_recall:
        middleware.append(make_recall_middleware(store, user_id))

    # Pillar ②: the sandbox can only see workspace/, so copy the skills in.
    backend = make_backend()
    shutil.copytree(SKILLS_DIR, "workspace/skills", dirs_exist_ok=True)

    return create_deep_agent(
        model=coordinator_model(),                       # plans and delegates
        backend=backend,                                 # ② files go to workspace/
        tools=[guide, *memory_tools],                    # ④ remember / recall
        subagents=build_specialists(worker, tools=[guide]),  # ③ delegation
        skills=["/skills/"],                             # the copied skills, as the sandbox sees them
        middleware=middleware,                           # ① planning + ② context (+ ④ Step 4)
        system_prompt=SYSTEM_PROMPT,
    )
