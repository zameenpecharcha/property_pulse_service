"""Hyderabad locality gazetteer used for extraction and nearby matching."""
from __future__ import annotations

import re
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

HYDERABAD_LOCALITIES: List[str] = [
    "Gachibowli",
    "Hitech City",
    "Madhapur",
    "Kondapur",
    "Jubilee Hills",
    "Banjara Hills",
    "Kukatpally",
    "Miyapur",
    "Manikonda",
    "Financial District",
    "Kokapet",
    "Narsingi",
    "Tellapur",
    "Nanakramguda",
    "Raidurg",
    "Begumpet",
    "Secunderabad",
    "Ameerpet",
    "Uppal",
    "LB Nagar",
    "Kompally",
    "Bachupally",
    "Nizampet",
    "KPHB",
    "Shamshabad",
    "MGBS",
    "Chandrayangutta",
    "Old City",
    "Mehdipatnam",
    "Tolichowki",
    "Attapur",
    "Tarnaka",
    "Habsiguda",
    "Dilsukhnagar",
    "Somajiguda",
    "Golconda",
    "Tirumalagiri",
    "Paradise",
    "Shameerpet",
]

NEARBY: Dict[str, List[str]] = {
    "kokapet": ["narsingi", "financial-district", "gandipet"],
    "narsingi": ["kokapet", "manikonda", "financial-district"],
    "gachibowli": ["financial-district", "nanakramguda", "raidurg", "hitech-city"],
    "financial-district": ["gachibowli", "nanakramguda", "kokapet", "narsingi"],
    "tellapur": ["kollur", "nallagandla", "gachibowli"],
    "hitech-city": ["madhapur", "gachibowli", "raidurg"],
    "madhapur": ["hitech-city", "kondapur", "jubilee-hills"],
    "kondapur": ["madhapur", "gachibowli", "kothaguda"],
    "manikonda": ["narsingi", "puppalaguda", "gachibowli"],
}


def slugify(value: str) -> str:
    text = (value or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def extract_localities(text: str, known: Optional[Sequence[str]] = None) -> List[str]:
    haystack = f" {(text or '').lower()} "
    found: List[str] = []
    for name in known or HYDERABAD_LOCALITIES:
        needle = f" {name.lower()} "
        if needle in haystack or name.lower() in (text or "").lower():
            if name not in found:
                found.append(name)
    return found


def nearby_names(locality: str) -> List[str]:
    slug = slugify(locality)
    nearby_slugs = NEARBY.get(slug, [])
    names = []
    lookup = {slugify(name): name for name in HYDERABAD_LOCALITIES}
    for item in nearby_slugs:
        names.append(lookup.get(item, item.replace("-", " ").title()))
    return names


def location_rank(
    item_localities: Iterable[str],
    item_city: Optional[str],
    item_state: Optional[str],
    preferred_localities: Sequence[str],
    preferred_city: Optional[str],
    preferred_state: Optional[str],
) -> int:
    item_slugs = {slugify(x) for x in item_localities if x}
    preferred_slugs = [slugify(x) for x in preferred_localities if x]
    for slug in preferred_slugs:
        if slug and slug in item_slugs:
            return 1
    nearby = set()
    for slug in preferred_slugs:
        nearby.update(NEARBY.get(slug, []))
        nearby.update(slugify(name) for name in nearby_names(slug.replace("-", " ")))
    if item_slugs & nearby:
        return 2
    if preferred_city and item_city and preferred_city.lower() == item_city.lower():
        return 3
    if preferred_state and item_state and preferred_state.lower() == item_state.lower():
        return 4
    return 5
