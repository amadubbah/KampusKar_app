"""
mixins.py
KampusKar - RatableMixin

A mixin is a small class that adds one ability to another class through
MULTIPLE INHERITANCE. RatableMixin lets an object collect star ratings.
It is used by Driver:

    class Driver(RatableMixin, Person)
"""


class RatableMixin:

    # Class attribute
    STAR_RANGE = (1, 5)

    def __init__(self, *args, rating_avg=0, rating_count=0, **kwargs):
        # Private attributes
        self.__ratings = []                      # list of star values added in this session
        self.__stored_avg = float(rating_avg or 0)
        self.__stored_count = int(rating_count or 0)
        # Pass everything else on to the next class in the MRO (Person)
        super().__init__(*args, **kwargs)

    def add_rating(self, stars):
        low, high = RatableMixin.STAR_RANGE
        if not low <= int(stars) <= high:
            raise ValueError(f"A rating must be between {low} and {high} stars.")
        self.__ratings.append(int(stars))

    @property
    def rating_count(self):
        return self.__stored_count + len(self.__ratings)

    @property
    def average_rating(self):
        if not self.rating_count:
            return 0.0
        total = self.__stored_avg * self.__stored_count + sum(self.__ratings)
        return round(total / self.rating_count, 2)

    def star_text(self):
        if not self.rating_count:
            return "No ratings yet"
        return f"{self.average_rating:.2f} / 5 from {self.rating_count} rating{'s' if self.rating_count != 1 else ''}"
