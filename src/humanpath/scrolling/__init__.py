"""Human-like scrolling with a mouse wheel, made from recordings of real people."""

from .library import Person, choose_person
from .wheel import Notch, Notches, browse, scroll

__all__ = ["Notch", "Notches", "Person", "browse", "choose_person", "scroll"]
