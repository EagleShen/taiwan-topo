"""tools/generate_suite.py: MAPID allocation, batches.mk editing, and a new
region's files as make reads them."""
from __future__ import annotations

import shutil
import subprocess
import sys

import click
import pytest

from conftest import TOOLS, load_tool

gs = load_tool("generate_suite.py")


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


# --- scan_used_mapids / find_next_mapid_pair --------------------------------

def test_scan_used_mapids_reads_every_spelling(tmp_path):
    write(tmp_path / "a" / "a_bc_dem.mk", "MAPID_HEX := 1001\n")
    write(tmp_path / "b" / "b_bc_dem_en.mk", "  MAPID_HEX:=20AB  # English\n")
    write(tmp_path / "c" / "c.mk", "TARGETS := styles\n# MAPID_HEX := 1fff in a comment\n")
    assert gs.scan_used_mapids(str(tmp_path)) == {0x1001, 0x20AB}


def test_next_mapid_pair_needs_both_slots_free(tmp_path):
    # 1 is taken on the native side, 2 on the English side: 3 is the first pair
    write(tmp_path / "x" / "x.mk", "MAPID_HEX := 1001\n")
    write(tmp_path / "y" / "y.mk", "MAPID_HEX := 2002\n")
    assert gs.find_next_mapid_pair(str(tmp_path)) == (0x1003, 0x2003)


def test_next_mapid_pair_skips_retired_ids(tmp_path, monkeypatch):
    monkeypatch.setattr(gs, "RETIRED_MAPIDS", {0x2001})
    assert gs.find_next_mapid_pair(str(tmp_path)) == (0x1002, 0x2002)


def test_next_mapid_pair_for_the_repository_is_free(root, monkeypatch):
    monkeypatch.chdir(root)
    used = gs.scan_used_mapids() | gs.RETIRED_MAPIDS
    native, english = gs.find_next_mapid_pair()
    assert native not in used and english not in used
    assert english - native == 0x1000


# --- add_to_batches -----------------------------------------------------------

BATCHES = """\
# header
TAIWAN_SUITES := taiwan taiwan_bc

WORLD_REGIONS := annapurna alps_core \\
                 jeju

ANNAPURNA_SUITES := annapurna annapurna_bc_dem annapurna_bc_dem_en
JEJU_SUITES := jeju jeju_bc_dem \\
               jeju_bc_dem_en

$(foreach r,$(WORLD_REGIONS),$(eval ...))
"""


def test_add_to_batches_appends_region_and_suites():
    out = gs.add_to_batches(BATCHES, "everest", ["everest", "everest_bc_dem", "everest_bc_dem_en"])
    assert "                 jeju everest\n" in out
    # after the last *_SUITES assignment, continuation lines included
    assert "               jeju_bc_dem_en\nEVEREST_SUITES := everest everest_bc_dem everest_bc_dem_en\n" in out
    # nothing else changes
    assert out.replace(" everest\n", "\n", 1).replace(
        "\nEVEREST_SUITES := everest everest_bc_dem everest_bc_dem_en", "") == BATCHES


def test_add_to_batches_wraps_long_world_regions_line():
    text = "WORLD_REGIONS := " + " ".join(f"r{i:02d}" for i in range(15)) + "\nA_SUITES := a\n"
    out = gs.add_to_batches(text, "a_very_long_region_name", ["x"])
    first, second = out.split("\n")[:2]
    assert first.endswith(" \\")
    assert second == " " * len("WORLD_REGIONS := ") + "a_very_long_region_name"


@pytest.mark.parametrize("region", ["annapurna", "jeju"])
def test_add_to_batches_refuses_a_region_already_there(region):
    with pytest.raises(click.UsageError):
        gs.add_to_batches(BATCHES, region, [region])


def test_add_to_batches_refuses_a_region_only_in_world_regions():
    text = BATCHES.replace("annapurna alps_core", "annapurna alps_core everest")
    with pytest.raises(click.UsageError, match="WORLD_REGIONS"):
        gs.add_to_batches(text, "everest", ["everest"])


# --- the generated files, as make reads them ---------------------------------

def make_tree(root, dest):
    """A work tree that generate_suite.py may write to: copies of Makefile, mk/
    and suites/, and links to the rest of the repository (styles/, docs/ ...,
    which make reads but the tool does not touch)."""
    shutil.copy(root / "Makefile", dest / "Makefile")
    shutil.copytree(root / "mk", dest / "mk")
    shutil.copytree(root / "suites", dest / "suites")
    for entry in root.iterdir():
        if entry.name not in {"Makefile", "mk", "suites", ".git"} and not entry.name.startswith(
                ("build", "install", "download")):
            (dest / entry.name).symlink_to(entry)


def print_vars(tree, suite, *names):
    out = subprocess.run(
        ["make", "-s", "--no-print-directory", "-C", str(tree), f"SUITE={suite}"]
        + [f"print-{n}" for n in names],
        check=True, stdout=subprocess.PIPE, encoding="utf-8").stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def generate(tree, *extra):
    return subprocess.run(
        [sys.executable, str(TOOLS / "generate_suite.py"),
         "--region", "Everest", "--region-lower", "everest",
         "--name-zh", "聖母峰", "--name-en", "Everest",
         "--lang", "ne", "--extract-file", "nepal-latest",
         "--left", "86.5", "--right", "87.2", "--bottom", "27.7", "--top", "28.2", *extra],
        cwd=tree, stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8")


def test_new_region_builds_rules_make_accepts(root, tmp_path):
    make_tree(root, tmp_path)
    used = gs.scan_used_mapids(str(tmp_path / "suites")) | gs.RETIRED_MAPIDS
    result = generate(tmp_path)
    assert result.returncode == 0, result.stderr

    v = print_vars(tmp_path, "everest_bc_dem", "REGION", "MAPID", "MAP_LANG", "TARGETS", "LEFT", "TOP")
    assert v["REGION"] == "Everest"
    assert v["MAP_LANG"] == "zh"
    assert (v["LEFT"], v["TOP"]) == ("86.5", "28.2")
    assert v["TARGETS"].split() == ["gmapsupp_zip", "gmap", "nsis"]
    native = int(v["MAPID"])
    assert native not in used

    en = print_vars(tmp_path, "everest_bc_dem_en", "MAPID", "MAP_LANG")
    assert en["MAP_LANG"] == "en"
    assert int(en["MAPID"]) == native + 0x1000

    batches = print_vars(tmp_path, "", "WORLD_REGIONS", "EVEREST_SUITES")
    assert batches["WORLD_REGIONS"].split()[-1] == "everest"
    assert batches["EVEREST_SUITES"].split() == ["everest", "everest_bc_dem", "everest_bc_dem_en"]


def test_no_elevation_region_names_suites_bc(root, tmp_path):
    make_tree(root, tmp_path)
    result = generate(tmp_path, "--no-elevation", "--landsea")
    assert result.returncode == 0, result.stderr
    assert sorted(p.name for p in (tmp_path / "suites" / "everest").iterdir()) == [
        "everest.mk", "everest_bc.mk", "everest_bc_en.mk", "region.mk"]
    v = print_vars(tmp_path, "everest", "TARGETS", "LANDSEA", "HGT", "ELEVATION_FILE")
    assert "gts_all" not in v["TARGETS"].split()
    assert v["LANDSEA"] == "true"
    assert v["HGT"] == "" and v["ELEVATION_FILE"] == ""

    # It needs no data prepared by hand (a DEM region needs hgt/<region>_hgtmix.zip),
    # so make -n all lists the whole build without a make error.
    for suite in ("everest", "everest_bc", "everest_bc_en"):
        dry = subprocess.run(["make", "-n", "-C", str(tmp_path), f"SUITE={suite}",
                              f"BUILD_DIR={tmp_path}/nx/build", f"DOWNLOAD_DIR={tmp_path}/nx/download",
                              "VERSION=2000.01.01", "all"],
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8")
        assert dry.returncode == 0, dry.stdout[-2000:]


def test_dry_run_writes_nothing(root, tmp_path):
    make_tree(root, tmp_path)
    before = (tmp_path / "suites" / "batches.mk").read_text(encoding="utf-8")
    result = generate(tmp_path, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert not (tmp_path / "suites" / "everest").exists()
    assert (tmp_path / "suites" / "batches.mk").read_text(encoding="utf-8") == before


def test_landsea_needs_no_elevation(root, tmp_path):
    make_tree(root, tmp_path)
    result = generate(tmp_path, "--landsea")
    assert result.returncode != 0
    assert "--landsea" in result.stderr
    assert not (tmp_path / "suites" / "everest").exists()


def test_existing_region_is_refused(root, tmp_path):
    make_tree(root, tmp_path)
    assert generate(tmp_path).returncode == 0
    again = generate(tmp_path)
    assert again.returncode != 0
    assert "already exists" in again.stderr
