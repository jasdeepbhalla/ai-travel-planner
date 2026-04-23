#!/usr/bin/env python3
"""
Travel Planner — Multi-Agent System
------------------------------------
Usage:
    python main.py
    python main.py --destination "Paris, France" --budget 4000 --interests "wine, art, cafes"
"""

import argparse
import os
from dotenv import load_dotenv
from crew import build_crew

load_dotenv()


def parse_args() -> dict:
    parser = argparse.ArgumentParser(description="AI Travel Planner — Multi-Agent System")
    parser.add_argument("--destination",    default="Tokyo, Japan",          help="Travel destination")
    parser.add_argument("--departure-date", default="2025-07-10",            help="Departure date (YYYY-MM-DD)")
    parser.add_argument("--return-date",    default="2025-07-15",            help="Return date (YYYY-MM-DD)")
    parser.add_argument("--budget",         default=3000.0, type=float,      help="Total budget in USD")
    parser.add_argument("--interests",      default="street food, temples, anime, local markets")
    parser.add_argument("--month",          default="July")
    args = parser.parse_args()

    return {
        "destination":    args.destination,
        "departure_date": args.departure_date,
        "return_date":    args.return_date,
        "budget_usd":     args.budget,
        "interests":      args.interests,
        "month":          args.month,
    }


def main():
    trip = parse_args()

    print("\n" + "═" * 60)
    print("  ✈️  AI Travel Planner — Multi-Agent System")
    print("═" * 60)
    print(f"  Destination:  {trip['destination']}")
    print(f"  Dates:        {trip['departure_date']} → {trip['return_date']}")
    print(f"  Budget:       ${trip['budget_usd']:,.0f} USD")
    print(f"  Interests:    {trip['interests']}")
    print("═" * 60 + "\n")

    # Warn if running in mock mode
    if not os.getenv("AMADEUS_CLIENT_ID"):
        print("ℹ️  No API keys detected — running in mock data mode.\n"
              "   Copy .env.example to .env and add real keys for live data.\n")

    crew = build_crew(trip)
    result = crew.kickoff()

    print("\n" + "═" * 60)
    print("  FINAL TRAVEL PLAN")
    print("═" * 60)
    print(result)


if __name__ == "__main__":
    main()
