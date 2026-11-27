from pathlib import Path

from flask import Flask, jsonify, request, send_file

from Optimizer import (DEFAULT_MAX_RANGE_KM, DEFAULT_SPEED_KMH, DEPOT,
                       ValidationError, plan_routes)

app = Flask(__name__)
BASE_DIR = Path(__file__).resolve().parent


@app.route("/")
def home():
    return send_file(BASE_DIR / "Map.html", mimetype="text/html", max_age=0)


@app.route("/health")
@app.route("/test")
def health():
    return "DRONE DELIVERY APPLICATION IS RUNNING"


@app.route("/api/config")
def config():
    """Defaults used by the web page."""
    return jsonify({
        "depot": DEPOT,
        "speed_kmh": DEFAULT_SPEED_KMH,
        "max_range_km": DEFAULT_MAX_RANGE_KM,
    })


@app.route("/optimize", methods=["POST"])
def optimize():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be JSON"}), 400

    try:
        plan = plan_routes(
            data.get("customers"),
            speed_kmh=data.get("speed_kmh"),
            max_range_km=data.get("max_range_km"),
        )
    except ValidationError as error:
        return jsonify({"error": str(error)}), 400

    return jsonify(plan)


if __name__ == "__main__":
    app.run(debug=True)
