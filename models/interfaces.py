"""
interfaces.py
KampusKar - Interfaces (abstract base classes)

Python has no "interface" keyword, so an interface is written as an abstract
base class (ABC) that only contains abstract methods. Any class that inherits
from it MUST implement those methods, otherwise Python will not let us create
an object of that class.
"""

from abc import ABC, abstractmethod


class Displayable(ABC):
    """Interface for any object that the GUI can show in a table or a detail box."""

    @abstractmethod
    def to_row(self):
        """Return the object's values as a tuple, one value per table column."""

    @abstractmethod
    def summary(self):
        """Return a one-line description of the object."""


class Storable(ABC):
    """Interface for any object that can be saved in the PostgreSQL database."""

    @abstractmethod
    def to_record(self):
        """Return a dictionary of column name -> value, ready to save."""

    @abstractmethod
    def validate(self):
        """Check the object's data. Return a list of problems (empty list = valid)."""
