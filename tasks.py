from crewai import Task
from agents import build_agents


def build_tasks(agents: dict, trip: dict) -> list[Task]:
    """
    Build all tasks for the travel planning pipeline.

    trip dict keys:
        destination     str   e.g. "Tokyo, Japan"
        departure_date  str   e.g. "2025-07-10"
        return_date     str   e.g. "2025-07-15"
        budget_usd      float e.g. 3000.0
        interests       str   e.g. "street food, temples, anime"
        month           str   e.g. "July"
    """
    destination = trip["destination"]
    departure = trip["departure_date"]
    returning = trip["return_date"]
    budget = trip["budget_usd"]
    interests = trip["interests"]
    month = trip["month"]

    # ------------------------------------------------------------------
    # Task 1 — Flights  (runs in parallel with Task 2)
    # ------------------------------------------------------------------
    flight_task = Task(
        description=(
            f"Search for round-trip flights to {destination}.\n"
            f"Departure: {departure} | Return: {returning}\n"
            f"Total trip budget: ${budget:.0f}\n"
            f"Allocate up to 30% of budget (${budget * 0.3:.0f}) for flights.\n"
            f"Return top 3 options with airline, price, duration, and your recommendation."
        ),
        expected_output=(
            "A ranked list of 3 flight options with airline name, route, price, "
            "duration, stops, and a clear recommendation with reasoning."
        ),
        agent=agents["flight"],
        async_execution=True,  # runs in parallel with hotel_task
    )

    # ------------------------------------------------------------------
    # Task 2 — Hotels  (runs in parallel with Task 1)
    # ------------------------------------------------------------------
    hotel_task = Task(
        description=(
            f"Search for hotels in {destination}.\n"
            f"Check-in: {departure} | Check-out: {returning}\n"
            f"Total trip budget: ${budget:.0f}\n"
            f"Target no more than $150/night. Prioritize central locations "
            f"with good public transit access.\n"
            f"Return top 3 options with name, location, nightly rate, total cost, and rating."
        ),
        expected_output=(
            "A ranked list of 3 hotel options with name, neighborhood, price per night, "
            "total stay cost, star rating, and a recommendation with reasoning."
        ),
        agent=agents["hotel"],
        async_execution=True,  # runs in parallel with flight_task
    )

    # ------------------------------------------------------------------
    # Task 3 — Weather  (depends on nothing, runs after parallel pair)
    # ------------------------------------------------------------------
    weather_task = Task(
        description=(
            f"Get the weather forecast and climate context for {destination} in {month}.\n"
            f"Travel dates: {departure} to {returning}\n"
            f"Provide: average temperature, rainfall likelihood, best times of day "
            f"for outdoor vs indoor activities, and packing recommendations."
        ),
        expected_output=(
            "Weather summary including temperature range, rainfall risk, UV index, "
            "daily pattern (morning/afternoon/evening conditions), and 3 actionable "
            "packing/planning tips."
        ),
        agent=agents["weather"],
    )

    # ------------------------------------------------------------------
    # Task 4 — Activities  (depends on weather)
    # ------------------------------------------------------------------
    activity_task = Task(
        description=(
            f"Build a day-by-day itinerary for {destination}.\n"
            f"Travel dates: {departure} to {returning} — that's 5 days.\n"
            f"Traveler interests: {interests}\n"
            f"Use the weather report from the previous task to schedule outdoor "
            f"activities in the morning and indoor activities during afternoon rain.\n"
            f"Include: attraction name, cost, duration, indoor/outdoor, and best time.\n"
            f"Also recommend 3 must-try food experiences with estimated cost."
        ),
        expected_output=(
            "A 5-day day-by-day itinerary with morning/afternoon/evening slots. "
            "Each activity includes name, type (indoor/outdoor), duration, estimated cost, "
            "and a one-line description. Includes a food highlights section."
        ),
        agent=agents["activity"],
        context=[weather_task],  # activity agent sees weather output
    )

    # ------------------------------------------------------------------
    # Task 5 — Budget  (depends on flights, hotels, activities)
    # ------------------------------------------------------------------
    budget_task = Task(
        description=(
            f"Calculate the complete budget breakdown for this trip.\n"
            f"Total budget: ${budget:.0f}\n"
            f"Use the costs from: flight search results, hotel search results, "
            f"and activity itinerary.\n"
            f"Also add $150 for miscellaneous (transit passes, SIM card, tips).\n"
            f"Flag any overages and suggest specific cuts if over budget."
        ),
        expected_output=(
            "A complete budget table showing flights, hotel, activities, and misc costs. "
            "Total vs budget comparison. Surplus or deficit with specific "
            "actionable recommendations if over budget."
        ),
        agent=agents["budget"],
        context=[flight_task, hotel_task, activity_task],  # sees all cost data
    )

    # ------------------------------------------------------------------
    # Task 6 — Critic  (sees everything)
    # ------------------------------------------------------------------
    critic_task = Task(
        description=(
            f"Review the complete travel plan for {destination} and find every flaw.\n\n"
            f"Check specifically:\n"
            f"1. Does the hotel check-in date match the flight arrival date?\n"
            f"2. Are any activities scheduled on days they're closed?\n"
            f"3. Is the daily schedule logistically feasible (travel time between spots)?\n"
            f"4. Does the itinerary reflect the traveler's stated interests: {interests}?\n"
            f"5. Are budget numbers consistent across all sections?\n"
            f"6. Any safety or practical concerns for {destination} in {month}?\n\n"
            f"Be ruthless. If the plan is solid, say so. If not, list every issue "
            f"with a specific fix for each."
        ),
        expected_output=(
            "A critique report with: APPROVED or NEEDS REVISION status, "
            "a numbered list of issues found (or 'No issues found'), "
            "specific fix for each issue, and a final confidence score (1-10)."
        ),
        agent=agents["critic"],
        context=[flight_task, hotel_task, weather_task, activity_task, budget_task],
    )

    return [
        flight_task,
        hotel_task,
        weather_task,
        activity_task,
        budget_task,
        critic_task,
    ]
