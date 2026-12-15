# How one message flows through the coach

One turn of the CLI (`uv run python -m wellness_coach`), for example "Give me a knee-safe week of workouts."

**Legend**

- **①②③④**: the pillar (① planning, ② context, ③ delegation, ④ memory).
- **$** in a box: a paid OpenAI call.
- Yellow boxes: the coordinator model, `gpt-5.6-sol` (the expensive one).
- Blue boxes: the worker model, `gpt-5.4-mini` (the cheap one).
- Green box: my Step 4 change (recall before every model call).
- The tool boxes are in the usual order for one turn. In the code, after each tool the
  result goes back to the coordinator, and the coordinator picks the next tool.

```mermaid
flowchart TD
    sam(["Sam types a message<br/>in the terminal"])

    subgraph mw["Middleware: runs before EVERY coordinator call"]
        summ["② SummarizationMiddleware<br/>past 24k tokens: $ recap old turns<br/>gpt-5.4-mini"]
        edit["② ContextEditingMiddleware<br/>past 12k tokens: clear old tool results<br/>keep the newest 4, free"]
        recall["④ Recall middleware, STEP 4<br/>$ embed the message, search the store<br/>add Sam's preferences to the prompt"]
    end

    coord{"$ Coordinator<br/>gpt-5.6-sol<br/>picks the next tool"}

    rtool["④ recall_preferences tool<br/>$ embed + search<br/>only if the model chooses to"]
    todos["① write_todos<br/>lay out the steps"]
    task["③ task<br/>hand off to a specialist"]
    write["② write_file<br/>/plan.md, /week-01-workouts.md, /day-03.md"]
    remember["④ remember_preference tool<br/>$ embed + save a new fact"]

    subgraph team["③ Specialists: each one gets its own fresh context window"]
        ex["$ exercise<br/>gpt-5.4-mini + search_guide"]
        nu["$ nutrition<br/>gpt-5.4-mini + search_guide"]
    end

    store[("④ Memory store<br/>InMemoryStore, namespace (sam, preferences)")]
    ws[("② workspace/<br/>sandbox, / is its root")]
    reply(["Reply: short summary<br/>+ the files it wrote"])

    sam --> summ
    summ --> edit
    edit --> recall
    recall -->|"system prompt + what I know about Sam"| coord
    coord --> rtool
    rtool --> todos
    todos --> task
    task -->|"task description: the request + Sam's constraints"| ex
    task --> nu
    ex -->|"a short plan back, not its whole history"| write
    nu --> write
    write --> remember
    remember --> reply

    recall -. "reads" .-> store
    rtool -. "reads" .-> store
    remember -. "writes" .-> store
    write -. "writes" .-> ws

    classDef coordm fill:#FFC145,color:#073B4C,stroke:#073B4C
    classDef workerm fill:#118AB2,color:#FFFFFF,stroke:#073B4C
    classDef step4 fill:#06D6A0,color:#073B4C,stroke:#073B4C,stroke-width:3px
    class coord coordm
    class summ,ex,nu workerm
    class recall step4
```

## Paid calls in one turn

| Turn | Coordinator calls (`gpt-5.6-sol`) | Worker calls (`gpt-5.4-mini`) | Embedding calls |
|---|---|---|---|
| "Suggest a snack" after `/new` (Step 4 run, #7) | 1: it answers straight away | 0 | 1: the recall middleware |
| A turn that uses tools | 1 per tool step, plus 1 for the reply | the specialist's own calls, plus a recap if the chat passed 24k | 1 per coordinator call (middleware), +1 per `recall_preferences`, +1 per `remember_preference` |

Before Step 4, the snack turn had 0 embedding calls, and it also had no recall.

## Three things the picture shows that the code hides

- **The store has three doors**: the recall tool, the remember tool and the Step 4
  middleware. It is not a `create_deep_agent` argument. If those three had built
  their own stores, each store would be empty from the others' point of view.
- **The recall middleware runs before every coordinator call, not once per turn.** In a
  turn with 10 tool steps, it can search the store up to about 11 times. That is the cost of
  "never forgets".
- **The specialists never see the store or the chat.** They know about Sam's knee and
  peanuts only from their own system prompt and from what the coordinator writes in the
  `task` description. They send back only a short plan, so the coordinator's context
  stayed between 4k and 10.6k tokens in Step 3.
