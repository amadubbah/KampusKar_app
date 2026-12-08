"""
feedback.py
KampusKar - Rating and Complaint classes
"""

from models.interfaces import Displayable


class Rating(Displayable):

    def __init__(self, ride_code, passenger, stars, comment=""):
        stars = int(stars)
        if not 1 <= stars <= 5:
            raise ValueError("Choose between 1 and 5 stars.")
        self.ride_code = ride_code
        self.passenger = passenger
        self.__stars = stars                  # private: a rating cannot be changed afterwards
        self.comment = (comment or "").strip()

    @property
    def stars(self):
        return self.__stars

    def to_row(self):
        return (self.ride_code, self.passenger, "★" * self.__stars, self.comment)

    def summary(self):
        return f"{self.ride_code}: {self.__stars} star{'s' if self.__stars != 1 else ''}"


class Complaint(Displayable):

    # Class attributes (tuples: fixed lists)
    CATEGORIES = ("Fare", "Safety", "Driver Conduct", "Lost Item", "Vehicle Condition", "App Problem", "Other")
    STATUSES = ("Open", "Investigating", "Resolved", "Dismissed")

    def __init__(self, passenger, category, description, ride_code=None, status="Open", complaint_id=None):
        if category not in Complaint.CATEGORIES:
            raise ValueError(f"Category must be one of: {', '.join(Complaint.CATEGORIES)}.")
        if len(str(description).strip()) < 10:
            raise ValueError("Please describe the problem in at least 10 characters.")
        self.complaint_id = complaint_id
        self.passenger = passenger
        self.category = category
        self.description = description.strip()
        self.ride_code = ride_code
        self.__status = status

    @property
    def status(self):
        return self.__status

    def is_serious(self):
        """Safety complaints are investigated at once (report section 8)."""
        return self.category == "Safety"

    def close(self, status, resolution):
        if status not in ("Resolved", "Dismissed"):
            raise ValueError("A complaint is closed as Resolved or Dismissed.")
        if len(str(resolution).strip()) < 5:
            raise ValueError("Write what was done about the complaint.")
        self.__status = status
        self.resolution = resolution

    def to_row(self):
        return (self.complaint_id, self.category, self.ride_code or "-", self.passenger, self.__status)

    def summary(self):
        return f"{self.category} complaint from {self.passenger} [{self.__status}]"
