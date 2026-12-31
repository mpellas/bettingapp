"""Locations, worked out from this file so the kit runs on the box (/workspace) or in any clone."""
import os

KIT = os.path.dirname(os.path.abspath(__file__))
NHL = os.path.dirname(os.path.dirname(KIT))      # nhl-sog/
REPO = os.path.dirname(NHL)
CACHE = os.path.join(KIT, '.cache')              # git-ignored; safe to delete
K_CHAMP = 21.864496795480857                     # champion NB dispersion
CHAL = '3386583f18'                              # frozen challenger used by the 7-test vote


def nhl(*p):
    return os.path.join(NHL, *p)


def cache(name):
    os.makedirs(CACHE, exist_ok=True)
    return os.path.join(CACHE, name)
