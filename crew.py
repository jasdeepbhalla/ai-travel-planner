from crewai import Crew, Process
from agents import build_agents
from tasks import build_tasks


def build_crew(trip: dict) -> Crew:
    """
    Assemble the travel planner crew for a given trip request.

    The pipeline:
      flight_task ──┐
                    ├──► weather_task ──► activity_task ──► budget_task ──► critic_task
      hotel_task  ──┘

    flight_task and hotel_task run in parallel (async_execution=True).
    All subsequent tasks run sequentially, each receiving prior task outputs via context=[].
    """
    agents = build_agents()
    tasks = build_tasks(agents, trip)

    crew = Crew(
        agents=list(agents.values()),
        tasks=tasks,
        process=Process.sequential,
        verbose=True,
        memory=False,       # stateless — each run is independent
        max_rpm=10,         # rate limit: max 10 LLM calls per minute
    )

    return crew
