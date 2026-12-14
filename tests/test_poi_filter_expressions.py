"""tools/poi-filter-expressions.py: turning the POI mapping into osmium
expressions (the osmium run itself is not tested here)."""
from __future__ import annotations

import pytest

from conftest import load_tool

pfe = load_tool("poi-filter-expressions.py")

MAPPING = """<?xml version="1.0" encoding="UTF-8"?>
<poi-mapping xmlns="http://mapsforge.org/poi-mapping">
  <category title="root">
    <mapping tag="Amenity=Toilets"/>
    <mapping tag="amenity=shelter"/>
    <mapping tag="natural=peak"/>
    <category title="nested">
      <mapping tag="tourism"/>
    </category>
  </category>
</poi-mapping>
"""


@pytest.mark.parametrize("s, ok", [
    ("amenity", True),
    ("alpine_hut", True),
    ("", False),
    ("a=b", False),
    ("a,b", False),
    ("a*", False),
    (" padded", False),
    ("trailing ", False),
])
def test_expressible(s, ok):
    assert bool(pfe.expressible(s)) is ok


def test_mapping_tags_lowercases_and_nests(tmp_path):
    path = tmp_path / "poi-mapping.xml"
    path.write_text(MAPPING, encoding="utf-8")
    assert pfe.mapping_tags(str(path)) == {
        "amenity": {"toilets", "shelter"},
        "natural": {"peak"},
        "tourism": {None},
    }


def test_mapping_tags_refuses_what_osmium_cannot_express(tmp_path):
    path = tmp_path / "poi-mapping.xml"
    path.write_text(MAPPING.replace("natural=peak", "name=a,b"), encoding="utf-8")
    with pytest.raises(SystemExit, match="cannot turn mapping tag"):
        pfe.mapping_tags(str(path))


def test_repository_poi_mappings_are_expressible(root):
    paths = sorted(root.glob("osm_scripts/*poi*mapping*.xml"))
    assert paths, "no POI mapping found under osm_scripts/"
    for path in paths:
        assert pfe.mapping_tags(str(path)), path
