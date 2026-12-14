"""What every suite in suites/ must hold, as make computes it (tools/suite_vars.py).

These read the suites only (make print-VAR), so they need none of the build
tools or downloads.
"""
from __future__ import annotations

import collections

import pytest

from conftest import ROOT, load_tool
from suite_vars import suite_vars

gs = load_tool("generate_suite.py")

# Suites that only make sense with a bounding box from the command line
NEEDS_COMMAND_LINE = {"exp"}


def all_suites():
    names = {p.stem for p in ROOT.glob("suites/*/*.mk")} | {p.stem for p in ROOT.glob("suites/*.mk")}
    return sorted(names - {"region", "batches"})


SUITES = all_suites()


@pytest.fixture(scope="module")
def suite_values():
    return {s: suite_vars(s, ["REGION", "TARGETS", "MAPID", "MAP_LANG"]) for s in SUITES}


def test_suites_found():
    assert len(SUITES) > 10


def test_every_suite_has_targets(suite_values):
    missing = [s for s, v in suite_values.items() if s not in NEEDS_COMMAND_LINE and not v.get("TARGETS")]
    assert missing == []


def test_garmin_suites_have_a_mapid(suite_values):
    garmin = {"gmap", "gmapsupp_zip", "nsis"}
    missing = [s for s, v in suite_values.items() if garmin & set(v.get("TARGETS", "").split()) and "MAPID" not in v]
    assert missing == []


def test_mapids_are_unique(suite_values):
    by_id = collections.defaultdict(list)
    for s, v in suite_values.items():
        if "MAPID" in v:
            by_id[int(v["MAPID"])].append(s)
    shared = {f"{k:04x}": v for k, v in by_id.items() if len(v) > 1}
    assert shared == {}


def test_mapids_are_four_hex_digits_and_not_retired(suite_values):
    # mk/garmin.mk cuts MAPID_LO_HEX / MAPID_HI_HEX out of a 4-digit hex MAPID
    bad = {s: v["MAPID"] for s, v in suite_values.items() if "MAPID" in v
           and not 0x1000 <= int(v["MAPID"]) <= 0xFFFF}
    assert bad == {}
    retired = {s: f"{int(v['MAPID']):04x}" for s, v in suite_values.items()
               if "MAPID" in v and int(v["MAPID"]) in gs.RETIRED_MAPIDS}
    assert retired == {}


def test_batches_name_existing_suites():
    regions = suite_vars("", ["WORLD_REGIONS"])["WORLD_REGIONS"].split()
    assert regions
    batch_vars = [f"{r.upper()}_SUITES" for r in regions] + ["TAIWAN_SUITES", "TAIPEI_SUITES"]
    values = suite_vars("", batch_vars)
    assert sorted(set(batch_vars) - set(values)) == [], "a region with no <REGION>_SUITES"
    unknown = {name: s for name, v in values.items() for s in v.split() if s not in SUITES}
    assert unknown == {}


def test_suite_vars_ignores_the_callers_environment(monkeypatch):
    # HGT=... in the environment must not stand in for a suite without one
    no_hgt = next(s for s in SUITES if s not in NEEDS_COMMAND_LINE and "HGT" not in suite_vars(s, ["HGT"]))
    monkeypatch.setenv("HGT", "/should/not/leak.zip")
    assert "HGT" not in suite_vars(no_hgt, ["HGT"])
