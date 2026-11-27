"""Command-line version of the Drone Delivery Route Optimizer.

Usage:
    python main.py          # enter customers interactively
    python main.py --demo   # run with sample Hyderabad customers
"""

import sys

from optimizer import (DEFAULT_MAX_RANGE_KM, DEFAULT_SPEED_KMH, ValidationError,
                       plan_routes)

DEMO_CUSTOMERS = [
    {"name": "Charminar Store", "location": "Charminar", "latitude": 17.3616, "longitude": 78.4747},
    {"name": "Hitech City Office", "location": "Hitech City", "latitude": 17.4435, "longitude": 78.3772},
    {"name": "Secunderabad Clinic", "location": "Secunderabad", "latitude": 17.4399, "longitude": 78.4983},
    {"name": "Banjara Hills Cafe", "location": "Banjara Hills", "latitude": 17.4126, "longitude": 78.4482},
    {"name": "LB Nagar Shop", "location": "LB Nagar", "latitude": 17.3457, "longitude": 78.5522},
]


def ask_float(prompt, default=None):
    while True:
        text = input(prompt).strip()
        if not text and default is not None:
            return default
        try:
            return float(text)
        except ValueError:
            print("  Please enter a number.")


def read_customers():
    count = 0
    while count <= 0:
        try:
            count = int(input("\nEnter number of customers: "))
        except ValueError:
            count = 0
        if count <= 0:
            print("  Please enter at least one customer.")

    customers = []
    for i in range(1, count + 1):
        print(f"\nCustomer {i}")
        customers.append({
            "name": input("Enter customer name: ").strip(),
            "location": input("Enter delivery location: ").strip(),
            "latitude": ask_float("Enter latitude: "),
            "longitude": ask_float("Enter longitude: "),
        })
    return customers


def print_plan(plan):
    print("\n====================================")
    print("       OPTIMIZED DELIVERY ROUTE")
    print("====================================")
    print("Algorithm:", plan["algorithm"])

    for trip in plan["trips"]:
        print(f"\n--- Trip {trip['trip']} "
              f"({trip['distance_km']} km, ~{trip['duration_min']} min) ---")
        print("Start: Delivery Center")
        for stop in trip["stops"]:
            print(f"  {stop['order']}. {stop['name']} - {stop['location']} "
                  f"(+{stop['leg_km']} km)")
        print(f"Return to Delivery Center (+{trip['return_leg_km']} km)")

    for item in plan["unreachable"]:
        print(f"\nWARNING: {item['name']} is out of range "
              f"(round trip {item['round_trip_km']} km)")

    print("\n------------------------------------")
    print("Total Delivery Distance:", plan["total_distance"], "KM")
    print("Estimated Total Time   :", plan["total_time_min"], "min")
    print("Unoptimized Distance   :", plan["naive_distance"], "KM")
    print(f"Distance Saved         : {plan['savings_km']} KM ({plan['savings_pct']}%)")
    print("\nRoute optimization completed!")


def main():
    print("====================================")
    print("    DRONE DELIVERY ROUTE OPTIMIZER")
    print("====================================")

    if "--demo" in sys.argv:
        customers = DEMO_CUSTOMERS
        speed, max_range = DEFAULT_SPEED_KMH, DEFAULT_MAX_RANGE_KM
    else:
        customers = read_customers()
        speed = ask_float(f"\nDrone speed in km/h [{DEFAULT_SPEED_KMH}]: ", DEFAULT_SPEED_KMH)
        max_range = ask_float(f"Max range per trip in km [{DEFAULT_MAX_RANGE_KM}]: ",
                              DEFAULT_MAX_RANGE_KM)

    try:
        print_plan(plan_routes(customers, speed, max_range))
    except ValidationError as error:
        print("\nError:", error)


if __name__ == "__main__":
    main()