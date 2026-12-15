"""Pinned PSA directory. User requests only read verified local data."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from pipeline.exceptions import PSGCServiceError

RELEASE = "2026-Q3"
AS_OF = "2026-09-30"
PUBLISHED = "2026-10-12"
SOURCE = "https://psa.gov.ph/system/files/scd/PSGC-3Q-2026-Publication-Datafile.xlsx"
SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "psgc" / (RELEASE + ".json")
COUNTS = {"region": 18, "province": 82, "city": 149, "municipality": 1493}
SNAPSHOT_SHA256 = "e7bdaa9c886e2b4ca17fa2639a7c1d3f682e086776894dacffdafb31ab5dd313"


class LocationError(ValueError):
    """The requested code, name or hierarchy is invalid."""


def folded(name):
    return " ".join(name.split()).casefold()


def aliases(name, kind):
    yield folded(name)
    if kind == "city":
        if name.startswith("City of "):
            yield folded(name[8:] + " City")
        elif name.endswith(" City"):
            yield folded("City of " + name[:-5])


class Directory:
    def __init__(self, places):
        if Counter(p["kind"] for p in places) != COUNTS:
            raise ValueError("Incomplete PSGC release")
        self.places = places
        self.codes = {}
        self.names = defaultdict(list)
        for p in places:
            for key, width in (("code", 10), ("legacy_code", 9)):
                code = p.get(key)
                if key == "legacy_code" and code is None:
                    continue
                if not re.fullmatch(r"[0-9]{%d}" % width, code) or code in self.codes:
                    raise ValueError("Invalid or duplicate PSGC code")
                self.codes[code] = p
            if not p["name"].strip():
                raise ValueError("Missing PSGC name")
            for name in aliases(p["name"], p["kind"]):
                self.names[name].append(p)
        for p in places:
            if p["kind"] == "region":
                continue
            region = self.codes.get(p["region_code"])
            if not region or region["kind"] != "region" or p["code"][:2] != region["code"][:2]:
                raise ValueError("Broken PSGC region")
            if p.get("province_code"):
                province = self.codes.get(p["province_code"])
                if (not province or province["kind"] != "province"
                        or province["region_code"] != p["region_code"]
                        or p.get("city_class") in ("ICC", "HUC")):
                    raise ValueError("Broken PSGC province")

    def lookup(self, code, *kinds):
        place = self.codes.get(code) if isinstance(code, str) else None
        if not place or place["kind"] not in kinds:
            raise LocationError("Choose a valid " + " or ".join(kinds) + " from the directory.")
        return place

    def select(self, region_code="", province_code="", locality_code=""):
        """Validate every supplied parent, deriving omitted parents from the deepest code."""
        region = self.lookup(region_code, "region") if region_code != "" else None
        province = self.lookup(province_code, "province") if province_code != "" else None
        town = self.lookup(locality_code, "city", "municipality") if locality_code != "" else None
        if province and town and town["province_code"] != province["code"]:
            raise LocationError("This city or municipality does not belong to the selected province.")
        child = town or province
        if region and child and child["region_code"] != region["code"]:
            raise LocationError("This location does not belong to the selected region.")
        return child or region

    def by_name(self, province, town=""):
        """Only a unique full match is safe. Never infer a province from a city name."""
        if not isinstance(province, str) or not isinstance(town, str):
            raise LocationError("Location names must be text.")
        parent = None
        if folded(province):
            matches = [p for p in self.names.get(folded(province), []) if p["kind"] == "province"]
            if len(matches) != 1:
                raise LocationError("Unknown province. Choose a location from the directory.")
            parent = matches[0]
        if not folded(town):
            return parent
        code = parent["code"] if parent else None
        matches = [p for p in self.names.get(folded(town), [])
                   if p["kind"] in ("city", "municipality") and
                   (not parent or p["province_code"] == code)]
        if len(matches) != 1 or matches[0]["province_code"] != code:
            raise LocationError("Choose a city or municipality from the correct region and province.")
        return matches[0]

    def legacy_code(self, province, town=""):
        try:
            place = self.by_name(province, town)
            if place and (not town or place["kind"] in ("city", "municipality")):
                return place["code"]
        except LocationError:
            pass
        return None

    def labels(self, place):
        parent = self.codes.get(place.get("province_code"))
        if place["kind"] == "province":
            return place["name"], ""
        return parent["name"] if parent else "", place["name"]

    def check_names(self, place, province, town):
        """A supplied code disambiguates equal names, including the two Naga cities."""
        expected, city = self.labels(place)
        if (not isinstance(province, str) or not isinstance(town, str)
                or folded(province) != folded(expected)
                or folded(town) not in aliases(city, place["kind"])):
            raise LocationError("The location names and PSGC codes do not match.")

    def selection(self, data, *, coverage=False):
        """Accept code paths or a unique legacy name pair, never contradictory inputs."""
        region = data.get("region_code", "")
        province = data.get("province_code", "")
        town = data.get("locality_code", "")
        selected = self.select(region, province, town)
        if coverage and data.get("coverage_code") is not None:
            target = self.lookup(data["coverage_code"], "province", "city", "municipality")
            if selected and selected["code"] not in (
                    target["code"], target["region_code"], target.get("province_code")):
                raise LocationError("The coverage code conflicts with the selected location.")
            selected = target
        prefix = "coverage_" if coverage else ""
        name = data.get(prefix + "province", "")
        city = data.get(prefix + "municipality", "")
        if name or city:
            if selected:
                self.check_names(selected, name, city)
            else:
                selected = self.by_name(name, city)
                if not selected:
                    raise LocationError("Choose a valid location.")
        return selected


def verified(data):
    # Normalize line endings for Windows Git checkouts. Reject even a count-preserving swap.
    if hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest() != SNAPSHOT_SHA256:
        raise ValueError("Unrecognized PSGC snapshot")
    return Directory(json.loads(data))


@lru_cache(maxsize=1)
def get_directory():
    try:
        return verified(SNAPSHOT.read_bytes())
    except (OSError, ValueError, TypeError, KeyError) as exc:
        raise PSGCServiceError("The verified PSGC directory is unavailable. Please retry later.") from exc


def get_provinces():
    return sorted(p["name"] for p in get_directory().places if p["kind"] == "province")
