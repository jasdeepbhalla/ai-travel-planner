import os
import httpx
from crewai.tools import tool

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _mock_mode(name: str) -> bool:
    """Return True if the required env var is missing — use mock data instead."""
    keys = {
        "flights": ["AMADEUS_CLIENT_ID", "AMADEUS_CLIENT_SECRET"],
        "hotels": ["RAPIDAPI_KEY"],
        "weather": ["OPENWEATHER_API_KEY"],
        "places": ["GOOGLE_PLACES_API_KEY"],
    }
    return not all(os.getenv(k) for k in keys.get(name, []))


# ---------------------------------------------------------------------------
# Flight Tool
# ---------------------------------------------------------------------------

@tool("search_flights")
def search_flights(destination: str, departure_date: str, return_date: str, budget_usd: float) -> str:
    """
    Search for round-trip flights to the destination within budget.
    Returns a list of flight options with airline, price, and duration.
    """
    if _mock_mode("flights"):
        return f"""
[MOCK] Flight options to {destination} ({departure_date} → {return_date}):

1. ANA Flight NH105
   Route: LAX → NRT | Duration: 11h 30m
   Price: $820 round-trip | Stops: Nonstop
   Luggage: 1 checked bag included

2. Japan Airlines JL061
   Route: LAX → HND | Duration: 12h 05m
   Price: $890 round-trip | Stops: Nonstop
   Luggage: 2 checked bags included

3. United Airlines UA837 (via SFO)
   Route: LAX → NRT | Duration: 14h 45m
   Price: $640 round-trip | Stops: 1
   Luggage: 1 checked bag included

Recommended: Option 1 (ANA) — best price/duration balance.
Budget remaining after flights (from ${budget_usd:.0f}): ${budget_usd - 820:.0f}
"""

    # Real Amadeus integration
    auth_url = "https://test.api.amadeus.com/v1/security/oauth2/token"
    with httpx.Client() as client:
        token_resp = client.post(auth_url, data={
            "grant_type": "client_credentials",
            "client_id": os.getenv("AMADEUS_CLIENT_ID"),
            "client_secret": os.getenv("AMADEUS_CLIENT_SECRET"),
        })
        token = token_resp.json()["access_token"]

        search_resp = client.get(
            "https://test.api.amadeus.com/v2/shopping/flight-offers",
            headers={"Authorization": f"Bearer {token}"},
            params={
                "originLocationCode": "LAX",
                "destinationLocationCode": "TYO",
                "departureDate": departure_date,
                "returnDate": return_date,
                "adults": 1,
                "maxPrice": int(budget_usd * 0.4),
                "max": 3,
                "currencyCode": "USD",
            },
        )
        offers = search_resp.json().get("data", [])

    if not offers:
        return "No flights found within budget."

    lines = []
    for i, offer in enumerate(offers, 1):
        price = offer["price"]["total"]
        seg = offer["itineraries"][0]["segments"][0]
        lines.append(
            f"{i}. {seg['carrierCode']} {seg['number']} | "
            f"{seg['departure']['iataCode']} → {seg['arrival']['iataCode']} | "
            f"${price}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Hotel Tool
# ---------------------------------------------------------------------------

@tool("search_hotels")
def search_hotels(destination: str, check_in: str, check_out: str, budget_per_night_usd: float) -> str:
    """
    Search for hotels at the destination within nightly budget.
    Returns hotel options with name, location, price per night, and rating.
    """
    if _mock_mode("hotels"):
        return f"""
[MOCK] Hotel options in {destination} ({check_in} → {check_out}):

1. Shinjuku Granbell Hotel ⭐⭐⭐⭐
   Location: Shinjuku (central, great transit access)
   Price: $145/night | Total (5 nights): $725
   Highlights: Walking distance to JR Shinjuku Station, city views

2. Citadines Shinjuku Tokyo ⭐⭐⭐⭐
   Location: Shinjuku
   Price: $120/night | Total (5 nights): $600
   Highlights: Kitchen facilities, great for longer stays

3. Asakusa View Hotel ⭐⭐⭐⭐
   Location: Asakusa (traditional area)
   Price: $110/night | Total (5 nights): $550
   Highlights: Views of Senso-ji Temple, traditional neighborhood

Recommended: Option 3 (Asakusa) — best value, unique cultural experience.
Budget/night limit: ${budget_per_night_usd:.0f} | All options are within budget.
"""

    with httpx.Client() as client:
        resp = client.get(
            "https://booking-com.p.rapidapi.com/v1/hotels/search",
            headers={
                "X-RapidAPI-Key": os.getenv("RAPIDAPI_KEY"),
                "X-RapidAPI-Host": "booking-com.p.rapidapi.com",
            },
            params={
                "dest_id": "-246227",  # Tokyo
                "dest_type": "city",
                "checkin_date": check_in,
                "checkout_date": check_out,
                "adults_number": 1,
                "room_number": 1,
                "order_by": "price",
                "filter_by_currency": "USD",
                "page_number": 0,
            },
        )
        hotels = resp.json().get("result", [])[:3]

    if not hotels:
        return "No hotels found."

    lines = []
    for i, h in enumerate(hotels, 1):
        lines.append(
            f"{i}. {h['hotel_name']} | "
            f"${h['min_total_price']:.0f} total | "
            f"Rating: {h.get('review_score', 'N/A')}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Weather Tool
# ---------------------------------------------------------------------------

@tool("get_weather_forecast")
def get_weather_forecast(destination: str, month: str) -> str:
    """
    Get weather forecast or historical averages for a destination in a given month.
    Returns temperature, precipitation likelihood, and travel tips.
    """
    if _mock_mode("weather"):
        return f"""
[MOCK] Weather for {destination} in {month}:

Average Temperature: 28°C (82°F) — hot and humid
Rainfall: High — July is peak rainy season (tsuyu ends late June, but humidity stays)
UV Index: Very High

Daily Pattern:
- Mornings: Overcast, 26°C — best for outdoor temples/shrines
- Afternoons: Hot + occasional thunderstorms, 31°C — plan indoor activities
- Evenings: Warm and pleasant, 27°C — ideal for street food, markets

Packing Tips: Light breathable clothing, compact umbrella, sunscreen SPF50+
Travel Tip: Visit outdoor spots (Ueno Park, Yanaka) in the morning.
             Save indoor spots (teamLab, Akihabara, museums) for afternoon storms.
"""

    with httpx.Client() as client:
        resp = client.get(
            "https://api.openweathermap.org/data/2.5/forecast",
            params={
                "q": destination,
                "appid": os.getenv("OPENWEATHER_API_KEY"),
                "units": "metric",
                "cnt": 7,
            },
        )
        data = resp.json()

    forecasts = data.get("list", [])
    if not forecasts:
        return "Weather data unavailable."

    summary = []
    for f in forecasts[:3]:
        summary.append(
            f"{f['dt_txt']}: {f['main']['temp']:.0f}°C, "
            f"{f['weather'][0]['description']}"
        )
    return "\n".join(summary)


# ---------------------------------------------------------------------------
# Activities Tool
# ---------------------------------------------------------------------------

@tool("search_activities")
def search_activities(destination: str, interests: str, avoid_rain: bool = False) -> str:
    """
    Search for activities, attractions, and restaurants at the destination.
    Pass interests (e.g. 'street food, temples, anime') and whether to prioritize
    indoor activities due to rain.
    """
    if _mock_mode("places"):
        rain_note = " (prioritizing indoor activities due to rain)" if avoid_rain else ""
        return f"""
[MOCK] Activities in {destination} for interests: {interests}{rain_note}

MUST-DO EXPERIENCES:
1. Tsukiji Outer Market — street food paradise, best 6-9am
   Cost: ~$15-30 | Indoor: Partial | Duration: 2-3 hours

2. Shibuya Crossing + Scramble Square Observatory
   Cost: $18 observatory | Indoor: Yes (observatory) | Duration: 2 hours

3. Senso-ji Temple (Asakusa)
   Cost: Free | Indoor: No | Duration: 1.5 hours (go morning)

4. teamLab Borderless Digital Art Museum
   Cost: $32 | Indoor: Yes ✓ | Duration: 2-3 hours (great rainy day pick)

5. Shinjuku Golden Gai — tiny bars, local izakayas
   Cost: ~$20-40 | Indoor: Yes ✓ | Duration: Evening, 3 hours

6. Akihabara Electric Town
   Cost: Free to browse | Indoor: Yes ✓ | Duration: 2-3 hours

7. Harajuku Takeshita Street + Meiji Shrine
   Cost: Free | Indoor: No | Duration: 2 hours

FOOD HIGHLIGHTS:
- Ichiran Ramen: $12/bowl — solo dining booths, iconic
- Depachika (department store basement food halls): ~$10-20
- Conveyor belt sushi (kaiten-zushi): ~$15-25

Estimated total activity budget: $150-200 for 5 days
"""

    with httpx.Client() as client:
        resp = client.get(
            "https://maps.googleapis.com/maps/api/place/textsearch/json",
            params={
                "query": f"things to do in {destination} {interests}",
                "key": os.getenv("GOOGLE_PLACES_API_KEY"),
                "type": "tourist_attraction",
            },
        )
        places = resp.json().get("results", [])[:6]

    if not places:
        return "No activities found."

    lines = []
    for i, p in enumerate(places, 1):
        lines.append(
            f"{i}. {p['name']} | "
            f"Rating: {p.get('rating', 'N/A')} | "
            f"{p.get('formatted_address', '')}"
        )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Budget Calculator Tool
# ---------------------------------------------------------------------------

@tool("calculate_budget")
def calculate_budget(
    total_budget_usd: float,
    flight_cost: float,
    hotel_total: float,
    activity_estimate: float,
    misc_estimate: float = 150.0,
) -> str:
    """
    Calculate total trip cost vs budget. Returns breakdown and surplus/deficit.
    misc_estimate covers transport, SIM card, tips — defaults to $150.
    """
    total_spent = flight_cost + hotel_total + activity_estimate + misc_estimate
    remaining = total_budget_usd - total_spent

    status = "✅ Within budget" if remaining >= 0 else "⚠️ Over budget"

    return f"""
Budget Breakdown:
  Flights:     ${flight_cost:>8.2f}
  Hotel:       ${hotel_total:>8.2f}
  Activities:  ${activity_estimate:>8.2f}
  Misc:        ${misc_estimate:>8.2f}
  ─────────────────────────
  Total:       ${total_spent:>8.2f}
  Budget:      ${total_budget_usd:>8.2f}
  Remaining:   ${remaining:>8.2f}

Status: {status}
{"💡 Tip: Switch to a cheaper hotel in Asakusa to save ~$175" if remaining < 0 else "🎉 You have room for a splurge dinner or day trip to Mt. Fuji!"}
"""
