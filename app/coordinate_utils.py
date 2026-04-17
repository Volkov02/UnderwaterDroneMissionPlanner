"""
Coordinate conversion utilities.
Converts GPS (lat/lng) to local coordinates (x, y in meters)
relative to an entry point (origin).
Uses flat Earth approximation — accurate for distances < 10 km.
"""

import math


def gps_to_local(entry_lat, entry_lng, point_lat, point_lng):
    """Convert GPS coordinates to local X, Y (meters) relative to entry point.

    X = East (positive) / West (negative)
    Y = North (positive) / South (negative)
    """
    R = 6371000  # Earth radius in meters
    dlat = math.radians(point_lat - entry_lat)
    dlng = math.radians(point_lng - entry_lng)
    avg_lat = math.radians((entry_lat + point_lat) / 2)

    y = dlat * R  # North-South
    x = dlng * R * math.cos(avg_lat)  # East-West

    return round(x, 3), round(y, 3)


def local_to_gps(entry_lat, entry_lng, x, y):
    """Convert local X, Y (meters) back to GPS coordinates."""
    R = 6371000
    avg_lat_rad = math.radians(entry_lat)

    dlat = y / R
    dlng = x / (R * math.cos(avg_lat_rad))

    return entry_lat + math.degrees(dlat), entry_lng + math.degrees(dlng)


def calc_bearing(lat1, lng1, lat2, lng2):
    """Calculate bearing (compass heading) from point 1 to point 2 in degrees."""
    dlng = math.radians(lng2 - lng1)
    lat1r = math.radians(lat1)
    lat2r = math.radians(lat2)

    y = math.sin(dlng) * math.cos(lat2r)
    x = math.cos(lat1r) * math.sin(lat2r) - math.sin(lat1r) * math.cos(lat2r) * math.cos(dlng)
    bearing = math.degrees(math.atan2(y, x))
    return round((bearing + 360) % 360, 1)


def calc_distance(lat1, lng1, lat2, lng2):
    """Calculate distance between two GPS points in meters (Haversine)."""
    R = 6371000
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (math.sin(dlat / 2) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlng / 2) ** 2)
    return round(R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a)), 2)


def generate_rover_commands(entry_point, waypoints):
    """Generate navigation commands for the rover.

    entry_point is used only as coordinate origin (0, 0).
    waypoints is the full ordered list (including entry if present).
    Commands are generated for each consecutive pair in order.

    Returns list of commands:
    [{"bearing": deg, "distance": m, "local_x": m, "local_y": m, ...}, ...]
    """
    commands = []

    for i in range(1, len(waypoints)):
        p1 = waypoints[i - 1]
        p2 = waypoints[i]

        bearing = calc_bearing(p1["lat"], p1["lng"], p2["lat"], p2["lng"])
        distance = calc_distance(p1["lat"], p1["lng"], p2["lat"], p2["lng"])
        local_x, local_y = gps_to_local(entry_point["lat"], entry_point["lng"], p2["lat"], p2["lng"])

        commands.append({
            "index": i,
            "bearing": bearing,
            "distance": distance,
            "local_x": local_x,
            "local_y": local_y,
            "type": p2.get("type", "waypoint"),
            "action": p2.get("action", "none"),
            "speed": p2.get("speed", 1.0),
            "pause_time": p2.get("pause_time", 0),
            "depth": p2.get("depth", 0),
            "note": p2.get("note", ""),
        })

    return commands
