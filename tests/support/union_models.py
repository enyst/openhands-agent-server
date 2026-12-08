from abc import ABC

from openhands.sdk.utils.models import DiscriminatedUnionMixin


class Animal(DiscriminatedUnionMixin, ABC):
    name: str


class Cat(Animal):
    pass


class Canine(Animal, ABC):
    pass


class Dog(Canine):
    barking: bool
