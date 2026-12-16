"""Reproduce the pinned directory with python -m scripts.refresh_psgc.

Only process the reviewed workbook bytes. A new quarter requires reviewing codes,
the publication hash, counts, hierarchy exceptions and the generated snapshot.
"""
import hashlib
import io
import json
import os
import tempfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import requests

from pipeline.exceptions import PSGCServiceError
from services import psgc

MIRROR = ("https://raw.githubusercontent.com/rbillyjames0221/psgc-api/"
          "983285a08dc9929c65f020dd59f632818cd91333/seed/PSGC-3Q-2026-Publication-Datafile.xlsx")
WORKBOOK_SHA256 = "8aad47f84e4f6317dc4222b9fe35d36b5d71f2b74ad8f0c7622289c131dc9a59"
KINDS = {"Reg": "region", "Prov": "province", "City": "city", "Mun": "municipality"}
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


def publication_rows(data):
    if hashlib.sha256(data).hexdigest() != WORKBOOK_SHA256:
        raise ValueError("Workbook differs from reviewed release")
    with ZipFile(io.BytesIO(data)) as book:
        with book.open("xl/sharedStrings.xml") as source:
            strings = ["".join(t.text or "" for t in item.iter(NS + "t"))
                       for item in ET.parse(source).getroot()]
        # Sheet four of this publication is PSGC. Exclude barangays and Manila subdistricts.
        with book.open("xl/worksheets/sheet4.xml") as source:
            for _, row in ET.iterparse(source):
                if row.tag != NS + "row":
                    continue
                cells = {}
                for cell in row.findall(NS + "c"):
                    key = cell.get("r")[0]
                    value = cell.findtext(NS + "v")
                    if value is not None and key in "BCDEG":
                        cells[key] = strings[int(value)] if cell.get("t") == "s" else value
                if cells.get("E") in KINDS:
                    yield cells
                row.clear()


def compile_directory(data):
    rows = list(publication_rows(data))
    provinces = {r["B"] for r in rows if r["E"] == "Prov"}
    if Counter(r["G"] for r in rows if r["E"] == "City") != {"HUC": 33, "ICC": 5, "CC": 111}:
        raise ValueError("City classes do not match the PSA national summary")
    places = []
    for row in sorted(rows, key=lambda r: r["B"]):
        code, kind = row["B"], KINDS[row["E"]]
        # The trailing a/ on Lucena is the workbook's statistical classification footnote.
        name = " ".join(row["C"].split()).removesuffix("a/") if code == "0431200000" else row["C"].strip()
        place = dict(code=code, name=name, kind=kind, legacy_code=row.get("D"))
        if kind != "region":
            place["region_code"] = code[:2] + "00000000"
        if kind in ("municipality", "city"):
            if kind == "city":
                place["city_class"] = row["G"]
            parent = code[:5] + "00000"
            # HUC and ICC independence overrides any statistical province prefix.
            # Pateros, Isabela City and the Special Geographic Area use non-province codes.
            if row.get("G") in ("HUC", "ICC") or code[:5] in ("13817", "09901", "19999"):
                place["province_code"] = None
            elif parent in provinces:
                place["province_code"] = parent
            else:
                raise ValueError("Unreviewed administrative relationship")
        places.append(place)
    psgc.Directory(places)
    lines = [json.dumps(p, ensure_ascii=False, separators=(",", ":")) for p in places]
    return ("[\n" + ",\n".join(lines) + "\n]\n").encode("utf-8")


def refresh(destination=psgc.SNAPSHOT):
    for url in (psgc.SOURCE, MIRROR):
        try:
            response = requests.get(url, timeout=(5, 20))
            response.raise_for_status()
            snapshot = compile_directory(response.content)
            psgc.verified(snapshot)
        except (requests.RequestException, ValueError, KeyError, TypeError):
            continue
        destination.parent.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(dir=destination.parent) as folder:
            staged = Path(folder) / "verified.json"
            staged.write_bytes(snapshot)
            os.replace(staged, destination)
        psgc.get_directory.cache_clear()
        return url
    raise PSGCServiceError("No verified publication available. Existing directory left unchanged.")


if __name__ == "__main__":
    try:
        print("Verified", psgc.RELEASE, "from", refresh())
    except PSGCServiceError as exc:
        raise SystemExit(str(exc)) from exc
