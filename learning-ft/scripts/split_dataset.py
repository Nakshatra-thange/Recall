"""Inspect preassigned groups before generation. Materialization is atomic per validated record in the generator."""

from recept.datasets.plans import main_plans
from recept.datasets.challenge import challenge_plans
from recept.tools import wire

if __name__ == "__main__":
    print(wire({p.group: p.split for p in main_plans() + challenge_plans()}))
