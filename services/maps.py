"""
maps.py
KampusKar - MapService: finds the road distance between two typed addresses.

It uses two free OpenStreetMap services (no account or key needed):
  1. Nominatim turns an address such as "Allen Town" into a map position
     (latitude and longitude), searching only inside Sierra Leone.
  2. OSRM measures the driving distance along real roads between two positions.

Every position that is found is saved in the PLACES table, so the same address
is found at once next time, even without internet. If the internet is down or
an address is not on the map, a MapError explains what happened and the
passenger simply types the distance instead.

The services ask for light use: at most one address search per second and an
application name in every request. MapService follows both rules.
"""

import json
import math
import time
import urllib.parse
import urllib.request

from models import Campus


class MapError(Exception):
    """Raised when a place or a route cannot be found; the message is shown to the user."""


class MapService:

    # Class attributes
    SEARCH_URL = "https://nominatim.openstreetmap.org/search"
    ROUTE_URL = "https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}"
    MAP_URL = "https://www.openstreetmap.org/directions?engine=fossgis_osrm_car&route={lat1},{lon1};{lat2},{lon2}"
    USER_AGENT = "KampusKar/1.0 (Limkokwing University student project)"
    TIMEOUT = 8                         # seconds to wait for an answer
    ROAD_FACTOR = 1.3                   # straight line x 1.3 = rough road distance, if the route service fails
    MIN_GAP = 1.0                       # seconds between two address searches (the service's rule)

    def __init__(self, place_repository, fetch=None):
        self._places = place_repository                     # composition: saves positions in the database
        self._fetch = fetch or MapService._download         # can be replaced by a fake one in tests
        self._last_search = 0.0

    # ------------------------------------------------------------------
    @staticmethod
    def _download(url):
        request = urllib.request.Request(url, headers={"User-Agent": MapService.USER_AGENT})
        with urllib.request.urlopen(request, timeout=MapService.TIMEOUT) as response:
            return json.loads(response.read().decode("utf-8"))

    @staticmethod
    def straight_line_km(a, b):
        """Distance 'as the crow flies' between two (latitude, longitude) positions (haversine formula)."""
        lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
        h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
        return 6371 * 2 * math.asin(math.sqrt(h))

    @staticmethod
    def search_text(place, campus):
        """What to search for: the campus itself for 'Main Gate' or 'LUCT', otherwise the address in the campus's city."""
        if campus.is_campus_place(place):
            return f"{campus.campus_name}, {campus.city}, Sierra Leone"
        return f"{' '.join(str(place).split())}, {campus.city}, Sierra Leone"

    # ------------------------------------------------------------------
    def locate(self, place, campus):
        """(latitude, longitude, name) of a typed place: from the PLACES table, or found on OpenStreetMap and saved."""
        query = MapService.search_text(place, campus)
        key = Campus.place_key(query)
        saved = self._places.find(key)
        if saved:
            return float(saved["latitude"]), float(saved["longitude"]), saved["display_name"]

        wait = self.MIN_GAP - (time.monotonic() - self._last_search)     # at most one search per second
        if wait > 0:
            time.sleep(wait)
        self._last_search = time.monotonic()
        url = MapService.SEARCH_URL + "?" + urllib.parse.urlencode(
            {"q": query, "format": "jsonv2", "countrycodes": "sl", "limit": 1})
        try:
            results = self._fetch(url)
        except Exception as exc:                                 # no internet, timeout, service busy
            raise MapError("The map could not be reached (check the internet connection). "
                           "Type the approximate distance instead.") from exc
        if not results:
            raise MapError(f"\"{place}\" was not found on the map. Add the area or a landmark "
                           "(for example \"Allen Town, Freetown\"), or type the distance.")
        lat, lon, name = float(results[0]["lat"]), float(results[0]["lon"]), results[0].get("display_name", query)
        try:
            self._places.save(key, name[:300], lat, lon)          # the database checks it is inside Sierra Leone
        except Exception as exc:
            raise MapError(f"\"{place}\" was found outside Sierra Leone. Please type a more exact address.") from exc
        return lat, lon, name

    def road_distance(self, place_from, place_to, campus):
        """Returns (km, note). The km is the driving distance along roads, rounded to 0.1 km."""
        a = self.locate(place_from, campus)
        b = self.locate(place_to, campus)
        url = MapService.ROUTE_URL.format(lat1=a[0], lon1=a[1], lat2=b[0], lon2=b[1]) + "?overview=false"
        try:
            answer = self._fetch(url)
            metres = answer["routes"][0]["distance"]
            km = round(max(metres / 1000, 0.5), 1)
            return km, f"Measured on the map along the roads: {km:g} km."
        except Exception:
            km = round(max(MapService.straight_line_km(a, b) * MapService.ROAD_FACTOR, 0.5), 1)
            return km, f"Road route not available, so this is an estimate from the map: about {km:g} km."

    def map_link(self, place_from, place_to, campus):
        """A web address that shows the route on OpenStreetMap in the browser."""
        a = self.locate(place_from, campus)
        b = self.locate(place_to, campus)
        return MapService.MAP_URL.format(lat1=a[0], lon1=a[1], lat2=b[0], lon2=b[1])
