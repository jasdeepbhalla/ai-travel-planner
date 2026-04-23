# AI Travel Planner — Multi-Agent System

A fully autonomous travel planning system built with [CrewAI](https://crewai.com). Give it a destination and budget — it coordinates 7 specialized AI agents to produce flights, hotels, a day-by-day itinerary, budget breakdown, and a final critique. No human intervention required.

```
$ python main.py --destination "Tokyo, Japan" --budget 3000 --interests "street food, temples, anime"

✈️  AI Travel Planner — Multi-Agent System
════════════════════════════════════════════
  Destination:  Tokyo, Japan
  Dates:        2025-07-10 → 2025-07-15
  Budget:       $3,000 USD
  Interests:    street food, temples, anime
════════════════════════════════════════════

[Flight Agent]    Searching for round-trip flights...
[Hotel Agent]     Searching for hotels in Tokyo...       ← runs in parallel
[Weather Agent]   Fetching July climate data...
[Activity Agent]  Building 5-day itinerary...
[Budget Agent]    Calculating costs...
[Critic Agent]    Reviewing the full plan...

FINAL TRAVEL PLAN
════════════════════════════════════════════
...
```

---

## How It Works

Most people's first instinct is to ask a single AI to plan a trip. It works — sort of. You get generic itineraries, hallucinated hotel names, and prices from last year.

The real problem: **you're asking one brain to be a flight expert, hotel critic, budget accountant, local guide, and travel critic simultaneously.** It context-switches constantly, loses track of constraints, and compounds errors silently.

This system solves that by doing what good teams do — giving each job to a specialist.

### The Architecture

```
User Input: "5 days in Tokyo, July, $3000 budget"
                        │
              ┌─────────▼─────────┐
              │   Orchestrator    │  ← coordinates everything
              └─────────┬─────────┘
                        │
          ┌─────────────┼─────────────┐
          ▼             ▼             ▼
   ┌─────────────┐            ┌─────────────┐
   │Flight Agent │            │ Hotel Agent │  ← run in PARALLEL
   └──────┬──────┘            └──────┬──────┘
          │                          │
          └──────────────────────────┘
                        │
              ┌─────────▼─────────┐
              │   Weather Agent   │
              └─────────┬─────────┘
                        │
              ┌─────────▼─────────┐
              │  Activity Agent   │  ← uses weather output
              └─────────┬─────────┘
                        │
              ┌─────────▼─────────┐
              │   Budget Agent    │  ← tallies all costs
              └─────────┬─────────┘
                        │
              ┌─────────▼─────────┐
              │   Critic Agent    │  ← reviews everything
              └─────────┬─────────┘
                        │
                 Final Travel Plan
```

---

## The 7 Agents

### 1. Orchestrator
The coordinator. It never answers travel questions itself — it delegates to specialists and synthesizes their outputs. This is the most important design decision: **a dumb reliable orchestrator beats a smart improvising one.**

### 2. Flight Agent
Searches for round-trip flights using the Amadeus API. Presents 3 options ranked by value. Allocated up to 30% of the total budget. Runs **in parallel** with the Hotel Agent — no reason to wait.

### 3. Hotel Agent
Searches for hotels via the Booking.com API. Prioritizes central locations with transit access. Runs **in parallel** with the Flight Agent.

> **Why parallel?** Flights and hotels have zero dependency on each other. Running them simultaneously cuts this phase from ~20s to ~10s. CrewAI handles this with `async_execution=True` on both tasks.

### 4. Weather Agent
Fetches historical averages and forecasts via OpenWeatherMap. Its output feeds directly into the Activity Agent — rainy afternoons get indoor-heavy schedules.

### 5. Activity Agent
Builds the day-by-day itinerary using Google Places API. Explicitly uses the weather report via `context=[weather_task]` — if July afternoons are stormy, outdoor temples go in the morning, teamLab goes in the afternoon.

> **The gotcha this solves:** Without context passing, the Activity Agent has no idea what the weather is. It would schedule outdoor activities during peak rain. Context is everything in multi-agent systems — if you don't pass it explicitly, it's gone.

### 6. Budget Agent
Tallies costs from all three specialist agents (flights + hotel + activities) plus a $150 misc buffer for transit passes, SIM cards, and tips. Flags overages with specific recommendations.

### 7. Critic Agent
The most underused pattern in most systems. Its prompt is deliberately adversarial:
- Does the hotel check-in match the flight arrival?
- Are activities scheduled on days they're closed?
- Can you actually travel between locations in the time allotted?
- Does the plan reflect the traveler's stated interests?

> **Why this matters:** LLMs are sycophantic by default — they'll approve plans they should reject. You have to prompt explicitly for criticism. The Critic Agent exists to catch errors *before* delivery, not after.

---

## File Structure

```
travel-planner/
├── main.py          # CLI entry point — parses args, kicks off the crew
├── agents.py        # All 7 agents — role, goal, backstory, tools assigned
├── tasks.py         # All 7 tasks — description, expected output, context wiring
├── crew.py          # Assembles agents + tasks into a Crew, sets process type
├── tools.py         # 5 tools — real API calls with mock fallback if keys missing
├── .env.example     # API keys template
└── requirements.txt # Python dependencies
```

Each file has a single responsibility — same principle applied to files as to agents.

---

## Key CrewAI Concepts

### Agent
```python
flight_agent = Agent(
    role="Flight Search Specialist",
    goal="Find the best value round-trip flights within budget.",
    backstory="You are a former airline analyst...",
    tools=[search_flights],
    allow_delegation=False,
)
```
`role` + `goal` + `backstory` shape how the LLM behaves. The backstory isn't fluff — it sets the reasoning style. A "former airline analyst" reasons differently about flight options than a generic assistant.

### Task
```python
flight_task = Task(
    description="Search for round-trip flights to Tokyo...",
    expected_output="A ranked list of 3 flight options with price and recommendation.",
    agent=agents["flight"],
    async_execution=True,   # run in parallel with hotel_task
)
```
`expected_output` is critical — it tells the agent what format to return, which makes downstream context passing reliable.

### Context Chaining
```python
activity_task = Task(
    ...
    context=[weather_task],  # activity agent receives weather output automatically
)

budget_task = Task(
    ...
    context=[flight_task, hotel_task, activity_task],  # sees all cost data
)
```
This is how agents share information. CrewAI injects the output of each context task into the receiving task's prompt. No manual string concatenation needed.

### Crew
```python
crew = Crew(
    agents=list(agents.values()),
    tasks=tasks,
    process=Process.sequential,
    verbose=True,
)
result = crew.kickoff()
```
`Process.sequential` runs tasks in order, respecting `async_execution` pairs. `kickoff()` starts the full pipeline and blocks until the Critic Agent returns the final plan.

### Tool
```python
@tool("search_flights")
def search_flights(destination: str, departure_date: str, ...) -> str:
    """Search for round-trip flights. Returns ranked options with prices."""
    ...
```
The docstring is part of the tool definition — the LLM reads it to decide when and how to call the tool. Write it like an API spec, not a code comment.

---

## Mock Mode

**All 5 tools work without real API keys.** If a key is missing, the tool returns realistic hardcoded data so the full agent pipeline runs end-to-end.

This means you can:
1. Run the full system with just an LLM key to understand the architecture
2. Swap in real API keys one tool at a time
3. Demo the system without rate limits or API costs

---

## Setup

### 1. Clone / navigate to the project
```bash
cd ~/code/agents/travel-planner
```

### 2. Install dependencies
```bash
pip install -r requirements.txt
```

### 3. Configure environment
```bash
cp .env.example .env
```

Edit `.env` and add at minimum:
```
OPENAI_API_KEY=sk-...
```

Optional — add real travel API keys for live data:

| Key | Where to get it | What it unlocks |
|---|---|---|
| `OPENAI_API_KEY` | platform.openai.com | **Required** — powers all agents |
| `AMADEUS_CLIENT_ID` + `SECRET` | developers.amadeus.com (free sandbox) | Real flight data |
| `OPENWEATHER_API_KEY` | openweathermap.org (free tier) | Real weather data |
| `GOOGLE_PLACES_API_KEY` | console.cloud.google.com (free tier) | Real activity search |
| `RAPIDAPI_KEY` | rapidapi.com → Booking.com API | Real hotel data |

### 4. Run
```bash
# Default: Tokyo, July, $3000
python main.py

# Custom trip
python main.py \
  --destination "Paris, France" \
  --departure-date "2025-09-01" \
  --return-date "2025-09-07" \
  --budget 4000 \
  --interests "wine, art, cafes, history" \
  --month "September"
```

---

## The Core Lesson

This system works because each agent has:
- **One job** — it doesn't context-switch
- **The right tools** — it can actually do its job
- **The right context** — it knows what upstream agents found
- **A clear output format** — downstream agents can rely on it

Multi-agent systems don't fail dramatically. They fail quietly — one agent at a time, compounding errors downstream. The Critic Agent is the safety net. The `context=[]` wiring is what prevents information loss. The mock fallbacks are what make the system testable without production credentials.

The travel planner is a toy example. The pattern — orchestrator, specialists, context chaining, adversarial critic — scales to anything.
