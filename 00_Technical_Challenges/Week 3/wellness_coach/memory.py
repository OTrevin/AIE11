"""Pillar ④ - Memory: remember the user across conversations.  ✏️ YOURS TO WRITE.

This is the Session 5 store, now living inside the harness (Deep Agents, Task 8).
The checkpointer gives memory *within* one conversation; the **store** gives
memory *across* conversations - so when Sam starts a fresh chat tomorrow, the
coach still knows about the bad knee and the peanut allergy without being told
again. You expose that store to the agent as two tools it can call.

Two functions:

    build_store()                 -> a semantic InMemoryStore (embeddings on)
    make_memory_tools(store, user_id) -> [remember_preference, recall_preferences]

Reference: Session 5 ``aimakerspace/stores.py`` (``create_memory_store``) and the
Deep Agents notebook, Task 8 (``remember_fact`` / ``recall_facts``). Read them,
then write your own - pasting them in is not the assignment.
"""

from __future__ import annotations

from uuid import uuid4

from langchain_core.tools import tool
from langchain_openai import OpenAIEmbeddings
from langgraph.store.memory import InMemoryStore

EMBED_MODEL = "text-embedding-3-small"
EMBED_DIMS = 1536


def build_store() -> InMemoryStore:
    """Create the long-term memory store, with semantic (embedding) search on.

    The coach recalls preferences *by meaning* ("suggest a snack" should surface
    "allergic to peanuts"), which needs an embedding index, not exact-key lookup.

    Returns:
        An ``InMemoryStore`` configured with an ``index`` of ``{"embed": <an
        OpenAIEmbeddings over EMBED_MODEL>, "dims": EMBED_DIMS}``.

    Hint:
        One ``OpenAIEmbeddings(...)`` and one ``InMemoryStore(index={...})``.
        See ``create_memory_store`` in Session 5's ``aimakerspace/stores.py``.

    ⚠️  In-memory means it is forgotten when the process exits. That's fine for
        the core challenge (one run, many conversations); making it survive a
        restart - SqliteStore / PostgresStore - is the headline Step 4 swap.
    """
    # The embeddings let the store search by meaning, not by exact words.
    embeddings = OpenAIEmbeddings(model=EMBED_MODEL)
    return InMemoryStore(index={"embed": embeddings, "dims": EMBED_DIMS})


def make_memory_tools(store: InMemoryStore, user_id: str) -> list:
    """Build the two tools that let the coach write and read the store.

    Both tools must close over ``store`` and a per-user namespace (so one
    person's preferences never leak into another's - e.g. ``(user_id,
    "preferences")``).

    Args:
        store: the store from ``build_store``.
        user_id: whose memory this is - scopes the namespace.

    Returns:
        A list of exactly two ``@tool`` functions:

        - ``remember_preference(preference: str) -> str`` - save one durable fact
          about the user (a goal, constraint, injury, allergy, or preference)
          under this user's namespace, then confirm it.
        - ``recall_preferences(query: str) -> str`` - semantic-search this user's
          namespace and return what relates to the query (or a clear "nothing
          yet" string).

    Hint:
        ``store.put(namespace, key, {"text": ...})`` to save (a ``uuid`` makes a
        fine key); ``store.search(namespace, query=..., limit=...)`` to recall -
        each hit's ``.value["text"]`` is what you stored. This is Deep Agents
        Task 8's ``remember_fact`` / ``recall_facts``, scoped to ``user_id``.
    """
    # One namespace per user, so Sam's notes never leak into another user's.
    namespace = (user_id, "preferences")

    @tool
    def remember_preference(preference: str) -> str:
        """Save one durable fact about the user: a goal, constraint, injury, allergy, or preference.

        Use this whenever the user tells you something that should still be true next time.

        Args:
            preference: The fact to remember, in one short sentence.
        """
        store.put(namespace, str(uuid4()), {"text": preference})
        return f"Remembered: {preference}"

    @tool
    def recall_preferences(query: str) -> str:
        """Look up what you already know about the user that relates to the request.

        Use this at the start of every non-trivial request, before planning or recommending.

        Args:
            query: What the user is asking about (for example "snack ideas").
        """
        hits = store.search(namespace, query=query, limit=5)
        if not hits:
            return "No preferences saved yet."
        return "\n".join(hit.value["text"] for hit in hits)

    return [remember_preference, recall_preferences]
