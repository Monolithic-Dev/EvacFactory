"""Evac family plugin registration."""

from evacfactory.core.plugin import REGISTRY
from evacfactory.families.evac.scene import EvacPlugin

REGISTRY["evac"] = EvacPlugin
