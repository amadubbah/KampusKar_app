"""
Unit tests for MapService, with a fake internet (no network or database needed).

    python -m unittest discover tests -v
"""

import unittest

from models import Campus, PickupPoint
from services.maps import MapError, MapService


class FakePlaces:
    """Stands in for PlaceRepository: keeps saved positions in a dictionary."""

    def __init__(self):
        self.rows = {}

    def find(self, key):
        return self.rows.get(key)

    def save(self, key, name, lat, lon):
        if not (6.8 <= lat <= 10.1 and -13.4 <= lon <= -10.2):
            raise ValueError("outside Sierra Leone")          # like the CHECK constraint
        self.rows[key] = {"display_name": name, "latitude": lat, "longitude": lon}


def fake_internet(positions, route_km=None):
    """Answers like Nominatim and OSRM. positions: words in the search text -> (lat, lon)."""
    calls = []

    def fetch(url):
        calls.append(url)
        if "nominatim" in url:
            for word, (lat, lon) in positions.items():
                if word in url.lower():
                    return [{"lat": str(lat), "lon": str(lon), "display_name": word.title() + ", Freetown"}]
            return []
        if route_km is None:
            raise OSError("route service down")
        return {"code": "Ok", "routes": [{"distance": route_km * 1000}]}
    fetch.calls = calls
    return fetch


class MapServiceTests(unittest.TestCase):

    def setUp(self):
        MapService.MIN_GAP = 0
        self.campus = Campus("LUCT", "Limkokwing University of Creative Technology", "Freetown", "Pilot", 2)
        self.campus.add_pickup_point(PickupPoint("Main Gate", is_standby=True))
        self.places = FakePlaces()

    def test_road_distance_and_saving(self):
        fetch = fake_internet({"limkokwing": (8.47, -13.22), "allen+town": (8.41, -13.13)}, route_km=16.84)
        maps = MapService(self.places, fetch)
        km, note = maps.road_distance("Main Gate", "Allen Town", self.campus)
        self.assertEqual(km, 16.8)
        self.assertIn("along the roads", note)
        self.assertEqual(len(self.places.rows), 2)                 # both places saved
        maps.road_distance("Allen Town", "Main Gate", self.campus)
        self.assertEqual(sum("nominatim" in u for u in fetch.calls), 2)   # second time: no new searches

    def test_estimate_when_route_service_fails(self):
        fetch = fake_internet({"limkokwing": (8.47, -13.22), "hamilton": (8.40, -13.25)}, route_km=None)
        km, note = MapService(self.places, fetch).road_distance("LUCT", "Hamilton", self.campus)
        self.assertGreater(km, 8)
        self.assertIn("estimate", note)

    def test_place_not_found(self):
        fetch = fake_internet({"limkokwing": (8.47, -13.22)}, route_km=5)
        with self.assertRaises(MapError):
            MapService(self.places, fetch).road_distance("Main Gate", "Nowhere Street", self.campus)

    def test_no_internet(self):
        def offline(url):
            raise OSError("no internet")
        with self.assertRaises(MapError):
            MapService(self.places, offline).road_distance("Main Gate", "Lumley", self.campus)

    def test_outside_sierra_leone_refused(self):
        fetch = fake_internet({"limkokwing": (8.47, -13.22), "london": (51.5, -0.12)}, route_km=5)
        with self.assertRaises(MapError):
            MapService(self.places, fetch).road_distance("Main Gate", "London", self.campus)

    def test_search_text(self):
        self.assertEqual(MapService.search_text("Main Gate", self.campus),
                         "Limkokwing University of Creative Technology, Freetown, Sierra Leone")
        self.assertEqual(MapService.search_text("  allen   town ", self.campus), "allen town, Freetown, Sierra Leone")


if __name__ == "__main__":
    unittest.main()
