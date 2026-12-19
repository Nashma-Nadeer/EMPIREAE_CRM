import math
from fastapi import HTTPException


def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    delta_lat = math.radians(lat2 - lat1)
    delta_lon = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius * c


def verify_company_location(
    employee_latitude,
    employee_longitude,
    company_latitude,
    company_longitude,
    allowed_radius,
    location_accuracy
):
    coordinates = [
        employee_latitude,
        employee_longitude,
        company_latitude,
        company_longitude,
        location_accuracy
    ]

    if not all(math.isfinite(value) for value in coordinates):
        raise HTTPException(400, "Invalid GPS coordinates.")

    if not -90 <= employee_latitude <= 90:
        raise HTTPException(400, "Invalid employee latitude.")

    if not -180 <= employee_longitude <= 180:
        raise HTTPException(400, "Invalid employee longitude.")

    if not -90 <= company_latitude <= 90:
        raise HTTPException(400, "Invalid company latitude.")

    if not -180 <= company_longitude <= 180:
        raise HTTPException(400, "Invalid company longitude.")

    if allowed_radius <= 0:
        raise HTTPException(400, "Invalid attendance radius.")

    if location_accuracy < 0 or location_accuracy > 50:
        raise HTTPException(403, "GPS accuracy is insufficient.")

    distance = calculate_distance(
        employee_latitude,
        employee_longitude,
        company_latitude,
        company_longitude
    )

    if distance > allowed_radius:
        raise HTTPException(
            403,
            "You are outside the company attendance area."
        )

    return {
        "verified": True,
        "distance": round(distance, 2),
        "message": "Company location verified."
    }