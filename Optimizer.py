
"""Core routing logic shared by the web app (app.py) and the CLI (main.py).
 
Pipeline:
    1. Validate customer input.
    2. Build a tour with the Nearest Neighbor heuristic.
    3. Improve it with 2-opt (removes crossing / wasteful legs).
    4. Split the tour into trips so no flight exceeds the drone's max range.
    5. Report distance, time and savings versus the unoptimized input order.
"""
 
import math
 
# Drone starting point / delivery center (Hyderabad)
DEPOT = {"name": "Delivery Center", "latitude": 17.3850, "longitude": 78.4867}
 
EARTH_RADIUS_KM = 6371.0088
DEFAULT_SPEED_KMH = 40.0
DEFAULT_MAX_RANGE_KM = 20.0   # max distance per battery charge (one trip)
STOP_TIME_MIN = 2.0           # time spent at each drop-off
MAX_CUSTOMERS = 100
 
 
class ValidationError(ValueError):
    """Raised when the input data is not usable."""
 
 
# --------------------------------------------------------------------------
# Distance
# --------------------------------------------------------------------------
def haversine(lat1, lon1, lat2, lon2):
    """Great-circle distance between two points, in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dlat = p2 - p1
    dlon = math.radians(lon2) - math.radians(lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(min(1.0, math.sqrt(a)))
 
 
def build_matrix(nodes):
    """Pairwise distance matrix. nodes[0] is the depot."""
    n = len(nodes)
    matrix = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            d = haversine(nodes[i]["latitude"], nodes[i]["longitude"],
                          nodes[j]["latitude"], nodes[j]["longitude"])
            matrix[i][j] = matrix[j][i] = d
    return matrix
 
 
# --------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------
def _number(value, field, index):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"Customer {index}: {field} must be a number")
    if not math.isfinite(number):
        raise ValidationError(f"Customer {index}: {field} must be a finite number")
    return number
 
 
def validate_customers(raw):
    """Return a cleaned list of customers or raise ValidationError."""
    if not isinstance(raw, list) or not raw:
        raise ValidationError("Add at least one customer")
    if len(raw) > MAX_CUSTOMERS:
        raise ValidationError(f"At most {MAX_CUSTOMERS} customers are supported")
 
    cleaned = []
    for i, item in enumerate(raw, start=1):
        if not isinstance(item, dict):
            raise ValidationError(f"Customer {i}: invalid format")
        name = str(item.get("name", "")).strip()
        if not name:
            raise ValidationError(f"Customer {i}: name is required")
        lat = _number(item.get("latitude"), "latitude", i)
        lon = _number(item.get("longitude"), "longitude", i)
        if not -90 <= lat <= 90:
            raise ValidationError(f"Customer {i}: latitude must be between -90 and 90")
        if not -180 <= lon <= 180:
            raise ValidationError(f"Customer {i}: longitude must be between -180 and 180")
        cleaned.append({
            "name": name,
            "location": str(item.get("location", "")).strip(),
            "latitude": lat,
            "longitude": lon,
        })
    return cleaned
 
 
def validate_settings(speed_kmh, max_range_km):
    speed = _setting(speed_kmh, DEFAULT_SPEED_KMH, "Drone speed")
    max_range = _setting(max_range_km, DEFAULT_MAX_RANGE_KM, "Max range")
    return speed, max_range
 
 
def _setting(value, default, label):
    if value in (None, ""):
        return default
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{label} must be a number")
    if not math.isfinite(number) or number <= 0:
        raise ValidationError(f"{label} must be greater than 0")
    return number
 
 
# --------------------------------------------------------------------------
# Algorithms (work on node indices; node 0 is the depot)
# --------------------------------------------------------------------------
def nearest_neighbor(matrix, indices):
    """Greedy tour: always fly to the closest unvisited customer."""
    unvisited = list(indices)
    order, current = [], 0
    while unvisited:
        nxt = min(unvisited, key=lambda k: matrix[current][k])
        order.append(nxt)
        unvisited.remove(nxt)
        current = nxt
    return order
 
 
def two_opt(matrix, order, max_passes=50):
    """Improve a closed tour (depot -> order -> depot) by reversing segments."""
    tour = [0] + list(order) + [0]
    n = len(order)
    for _ in range(max_passes):
        improved = False
        for i in range(1, n):
            for j in range(i + 1, n + 1):
                a, b = tour[i - 1], tour[i]
                c, d = tour[j], tour[j + 1]
                if matrix[a][c] + matrix[b][d] < matrix[a][b] + matrix[c][d] - 1e-9:
                    tour[i:j + 1] = reversed(tour[i:j + 1])
                    improved = True
        if not improved:
            break
    return tour[1:-1]
 
 
def split_trips(matrix, order, max_range):
    """Cut a tour into trips whose round-trip length is <= max_range.
 
    Returns (trips, unreachable). A customer whose own round trip from the
    depot exceeds the range can never be served and is reported separately.
    """
    trips, unreachable = [], []
    current, length, last = [], 0.0, 0
    for node in order:
        if 2 * matrix[0][node] > max_range + 1e-9:
            unreachable.append(node)
            continue
        extended = length + matrix[last][node] + matrix[node][0]
        if current and extended > max_range + 1e-9:
            trips.append(current)
            current, length, last = [], 0.0, 0
        length += matrix[last][node]
        current.append(node)
        last = node
    if current:
        trips.append(current)
    return trips, unreachable
 
 
def trip_length(matrix, trip):
    path = [0] + trip + [0]
    return sum(matrix[a][b] for a, b in zip(path, path[1:]))
 
 
# --------------------------------------------------------------------------
# Public API
# --------------------------------------------------------------------------
def plan_routes(raw_customers, speed_kmh=None, max_range_km=None, depot=DEPOT):
    """Validate input and return a full delivery plan (JSON-serialisable)."""
    customers = validate_customers(raw_customers)
    speed, max_range = validate_settings(speed_kmh, max_range_km)
 
    nodes = [depot] + customers
    matrix = build_matrix(nodes)
    indices = list(range(1, len(nodes)))
 
    order = two_opt(matrix, nearest_neighbor(matrix, indices))
    trips, unreachable = split_trips(matrix, order, max_range)
 
    # Baseline: visit customers in the order they were entered
    naive_trips, _ = split_trips(matrix, indices, max_range)
    naive_distance = sum(trip_length(matrix, t) for t in naive_trips)
 
    result_trips, total_distance, total_time = [], 0.0, 0.0
    for number, trip in enumerate(trips, start=1):
        path = [0] + trip + [0]
        stops = []
        for position, node in enumerate(trip, start=1):
            c = nodes[node]
            stops.append({
                "order": position,
                "name": c["name"],
                "location": c["location"],
                "latitude": c["latitude"],
                "longitude": c["longitude"],
                "leg_km": round(matrix[path[position - 1]][node], 2),
            })
        distance = trip_length(matrix, trip)
        minutes = distance / speed * 60 + STOP_TIME_MIN * len(trip)
        total_distance += distance
        total_time += minutes
        result_trips.append({
            "trip": number,
            "stops": stops,
            "return_leg_km": round(matrix[trip[-1]][0], 2),
            "distance_km": round(distance, 2),
            "duration_min": round(minutes, 1),
        })
 
    savings_km = max(0.0, naive_distance - total_distance)
    savings_pct = (savings_km / naive_distance * 100) if naive_distance else 0.0
 
    return {
        "depot": depot,
        "trips": result_trips,
        "total_distance": round(total_distance, 2),
        "total_time_min": round(total_time, 1),
        "naive_distance": round(naive_distance, 2),
        "savings_km": round(savings_km, 2),
        "savings_pct": round(savings_pct, 1),
        "unreachable": [
            {"name": nodes[n]["name"], "location": nodes[n]["location"],
             "round_trip_km": round(2 * matrix[0][n], 2)}
            for n in unreachable
        ],
        "settings": {"speed_kmh": speed, "max_range_km": max_range},
        "algorithm": "Nearest Neighbor + 2-opt",
    }
 
