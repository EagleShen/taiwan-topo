"""tools/diff-build-rules.py: what it treats as noise, and its exit status."""
from __future__ import annotations

from conftest import load_tool

dbr = load_tool("diff-build-rules.py")

DUMP = """\
##### SUITE=taiwan vars
VAR MAKEFILE_LIST= Makefile mk/config.mk
VAR .SHELLSTATUS=0
VAR REGION=Taiwan
##### SUITE=taiwan rules
mk/osm.mk:
.PHONY: all clean
build/taiwan.map: build/taiwan.pbf
##### SUITE=taiwan all
osmium extract ...
"""


def dump(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_sections_split_on_headers(tmp_path):
    s = dbr.sections(dump(tmp_path, "a.txt", "junk before\n" + DUMP))
    assert list(s) == ["SUITE=taiwan vars", "SUITE=taiwan rules", "SUITE=taiwan all"]
    assert s["SUITE=taiwan all"] == ["osmium extract ..."]


def test_normalize_drops_noise_variables():
    lines = ["VAR MAKEFILE_LIST= a b", "VAR .SHELLSTATUS=1", "VAR REGION=Taiwan"]
    assert dbr.normalize("vars", lines) == ["VAR REGION=Taiwan"]


def test_normalize_rules_ignores_makefiles_and_phony_order():
    lines = ["mk/osm.mk:", "suites/taiwan/taiwan.mk:", ".PHONY: b a", "x: y"]
    assert dbr.normalize("rules", lines) == [".PHONY: a b", "x: y"]


def test_normalize_keeps_command_order():
    assert dbr.normalize("all", ["b", "a"]) == ["b", "a"]


def test_same_dump_exits_0(tmp_path, capsys):
    before = dump(tmp_path, "before.txt", DUMP)
    after = dump(tmp_path, "after.txt", DUMP.replace("Makefile mk/config.mk", "Makefile")
                 .replace(".PHONY: all clean", ".PHONY: clean all"))
    assert dbr.main([before, after]) == 0
    assert "DIFF" not in capsys.readouterr().out


def test_changed_command_exits_1(tmp_path, capsys):
    before = dump(tmp_path, "before.txt", DUMP)
    after = dump(tmp_path, "after.txt", DUMP.replace("osmium extract", "osmium tags-filter"))
    assert dbr.main([before, after]) == 1
    out = capsys.readouterr().out
    assert "--- SUITE=taiwan all (2 lines)" in out
    assert "+osmium tags-filter ..." in out


def test_allow_lets_an_expected_change_through(tmp_path):
    before = dump(tmp_path, "before.txt", DUMP)
    after = dump(tmp_path, "after.txt", DUMP.replace("osmium extract", "osmium tags-filter"))
    assert dbr.main(["--allow", "osmium (extract|tags-filter)", before, after]) == 0


def test_missing_section_exits_1(tmp_path, capsys):
    before = dump(tmp_path, "before.txt", DUMP)
    after = dump(tmp_path, "after.txt", DUMP.split("##### SUITE=taiwan all")[0])
    assert dbr.main([before, after]) == 1
    assert "only in" in capsys.readouterr().out
