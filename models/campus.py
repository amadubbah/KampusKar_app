"""
campus.py
KampusKar - Campus, PickupPoint and Route

A Campus HAS pickup points (a list) and routes (a dictionary: destination -> km).
This is composition: the pickup points and routes belong to their campus.
"""


class PickupPoint:

    def __init__(self, name, description="", is_standby=False, point_id=None):
        self.point_id = point_id
        self.name = name
        self.description = description
        self.is_standby = is_standby          # drivers wait here at peak times

    def __str__(self):
        return self.name + (" (standby point)" if self.is_standby else "")


class Campus:

    # Class attribute: the four roll-out phases in the report (a tuple: they never change)
    PHASES = ("Prototype", "Limkokwing pilot", "Other Freetown campuses", "Partnerships and wider expansion")

    def __init__(self, campus_code, campus_name, city, status="Planned", launch_phase=3, campus_id=None):
        if not Campus.is_valid_code(campus_code):
            raise ValueError("Campus code must be 2 to 8 capital letters, e.g. LUCT.")
        # Private attributes
        self.__campus_code = campus_code
        self.__pickup_points = []             # list of PickupPoint objects
        self.__routes = {}                    # dictionary: destination -> distance in km
        # Public attributes
        self.campus_id = campus_id
        self.campus_name = campus_name
        self.city = city
        self.status = status
        self.launch_phase = launch_phase

    @property
    def campus_code(self):
        return self.__campus_code

    def add_pickup_point(self, point):
        if any(p.name == point.name for p in self.__pickup_points):
            raise ValueError(f"{point.name} already exists on {self.__campus_code}.")
        self.__pickup_points.append(point)

    def add_route(self, destination, distance_km):
        if float(distance_km) <= 0:
            raise ValueError("Distance must be more than 0 km.")
        self.__routes[destination] = float(distance_km)

    def pickup_points(self):
        return list(self.__pickup_points)

    def destinations(self):
        return sorted(self.__routes)

    def distance_to(self, destination):
        if destination not in self.__routes:
            raise KeyError(f"{self.__campus_code} has no route to {destination}.")
        return self.__routes[destination]

    # ---- typed places (the passenger can type any place) ----
    @staticmethod
    def place_key(place):
        """'calaba  town' and 'Calaba Town' are the same place."""
        return " ".join(str(place or "").lower().split())

    def is_campus_place(self, place):
        """True for a pickup point ('Main Gate'), 'LUCT Main Gate', the code 'LUCT' or part of the name ('Limkokwing')."""
        key = Campus.place_key(place)
        points = {Campus.place_key(p.name) for p in self.__pickup_points}
        points |= {Campus.place_key(f"{self.__campus_code} {p.name}") for p in self.__pickup_points}
        return (key in points or key == self.__campus_code.lower()
                or (len(key) >= 4 and key in Campus.place_key(self.campus_name)))

    def find_distance(self, place_a, place_b):
        """Distance of a saved route between two typed places, in either direction, or None."""
        for campus_end, other_end in ((place_a, place_b), (place_b, place_a)):
            if self.is_campus_place(campus_end):
                for destination, km in self.__routes.items():
                    if Campus.place_key(destination) == Campus.place_key(other_end):
                        return km
        return None

    def place_suggestions(self):
        """Places offered while typing: the campus's pickup points, its name, and its saved destinations."""
        short_name = self.campus_name.split(" University")[0].split(" College")[0]
        return ([p.name for p in self.__pickup_points] + [short_name, self.__campus_code]
                + sorted(self.__routes, key=self.__routes.get))

    def phase_name(self):
        return Campus.PHASES[self.launch_phase - 1]

    def is_operating(self):
        return self.status in ("Pilot", "Active")

    @staticmethod
    def is_valid_code(code):
        code = str(code)
        return 2 <= len(code) <= 8 and code.isalpha() and code.isupper()

    def __str__(self):
        return f"{self.__campus_code} - {self.campus_name}"
