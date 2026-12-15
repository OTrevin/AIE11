# Decisions

One row, one decision. Week 1 was retrieval; Week 2 was the agent and its boundary;
this week is the **harness** - the engineering around the loop that lets it run a long,
multi-step job without drowning in its own context. By Week 5 this file explains the
decisions you made across the whole bootcamp.

## Harness, week 3

**What I changed**

I added a custom middleware (`make_recall_middleware` in `agent.py`) that searches Sam's saved preferences before every model call and adds them to the system prompt. The `recall_preferences` tool is still there.

**Why**

In Step 3, after `/new`, "Suggest a snack" got an answer with no tool calls at all, so `recall_preferences` never ran. It only looked right because the peanut allergy is also hard-coded in the system prompt. To see the real failure I tested a fact that is only in memory: tell the coach "I'm lactose intolerant", `/new`, ask for a snack, 3 runs each.
Before (tool only): 2 of 3. In one run it skipped recall and suggested Greek yogurt.
After (middleware): 3 of 3 dairy-free, and 2 of those runs called no tools at all, so the fact could only have come from the middleware.

**What would change my mind**

The middleware runs before every model call, not once per turn. It adds about 100 tokens and one embedding call each time, even when the question has nothing to do with Sam, and the coach still calls the recall tool itself on most turns, so memory is often recalled twice. With a handful of facts this is cheap. If the store grows to many facts and the injected ones start to be off-topic, or the extra calls show up in the latency, I would recall once per turn, or go back to the tool with a stronger "always recall first" rule and measure the miss rate again.

---

## Spawn vs. route: why a deep agent? (answer this one too)

**The call:** Session 6 showed two routes to the same idea - a **deep agent** that
*spawns* subagents (the library manages their context), and a LangGraph **team** with a
**supervisor** that *routes* to specialists (you wire every edge). You built the spawn
version.

> In two or three lines: for this 30-day coach, what did spawning buy you over an
> explicit routed team, and where - if anywhere - would the routed version have been the
> better call? (If you built the supervisor version as your augmentation, answer it the
> other way round.)

Spawning gave me the specialists for one dict each, with no edges to wire. Each one works in its own context window and sends back only a short plan, so the coordinator stayed between 4k and 10.6k tokens in Step 3. The price is that the coordinator decides when to spawn. In Step 3, on turn 1 it spawned an extra general-purpose reviewer (135 s for one turn), and in the Step 4 run it sent every daily check-in to the exercise specialist. For a fixed path like the daily check-in (read the plan, log the day to a file, reply), a routed graph would have been better: same steps every time, cheaper and faster.
