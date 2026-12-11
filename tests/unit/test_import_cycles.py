from itertools import permutations

from tools.import_cycles import cycle_findings


def test_cycle_points_to_changed_import_and_shows_entire_loop() -> None:
    before = {
        "src/app/__init__.py": b"config = {}\nfrom .service import run",
        "src/app/service.py": b"import os, app.db.store as store",
        "src/app/db/store.py": b"",
    }
    after = {**before, "src/app/db/store.py": b"import os\nfrom .. import config"}
    (finding,) = cycle_findings(before, after, ["src"])
    assert finding["check_id"] == "MAINTAINABILITY_IMPORT_CYCLE"
    assert finding["severity"] == "stop_ship"
    assert finding["message"].startswith("src/app/db/store.py:2:")
    assert "app.db.store -> app -> app.service -> app.db.store" in finding["message"]


def test_new_module_resolves_previously_external_import_across_roots() -> None:
    before = {"src/a.py": b"from api import view"}
    after = {**before, "lib/api/view.py": b"import a"}
    assert cycle_findings(before, after, ["src"]) == []
    (finding,) = cycle_findings(before, after, ["src", "lib"])
    assert "lib/api/view.py:1" in finding["message"]
    assert "api.view -> a -> api.view" in finding["message"]


def test_relative_submodule_import_takes_precedence_over_package() -> None:
    after = {
        "pkg/__init__.py": b"",
        "pkg/a.py": b"from . import b as sibling",
        "pkg/b.py": b"from .a import helper",
    }
    (finding,) = cycle_findings({}, after, ["."])
    assert "pkg.a -> pkg.b -> pkg.a" in finding["message"]


def test_existing_cycle_is_quiet_unless_new_edge_closes_another_cycle() -> None:
    before = {"a.py": b"import b", "b.py": b"import c", "c.py": b"import a"}
    assert cycle_findings(before, {**before, "a.py": b"\nimport b as renamed"}, ["."]) == []
    assert cycle_findings(before, {**before, "a.py": b""}, ["."]) == []
    (finding,) = cycle_findings(before, {**before, "a.py": b"import b, c"}, ["."])
    assert "a -> c -> a" in finding["message"]


def test_only_resolved_direct_imports_in_configured_roots() -> None:
    after = {
        "src/app/a.py": b"""import json, external.b
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from . import b
def run():
    from . import b
""",
        "src/app/b.py": b"from . import a",
        "src/app/json.py": b"from . import a",
        "src2/external/b.py": b"import app.a",
    }
    assert cycle_findings({}, after, ["src"]) == []
    assert cycle_findings({}, {"a.py": b"import b", "b.py": b"import a"}, []) == []


def test_one_witness_per_component_in_stable_order() -> None:
    after = {
        "a.py": b"import b, c", "b.py": b"import a", "c.py": b"import a",
        "d.py": b"import e, a", "e.py": b"import d",
    }
    findings = cycle_findings({}, after, ["."])
    assert len(findings) == 2
    assert findings == cycle_findings({}, dict(reversed(after.items())), ["."])
    assert any("a -> b -> a" in finding["message"] for finding in findings)
    assert any("d -> e -> d" in finding["message"] for finding in findings)


def test_unreadable_sources_in_either_snapshot_block_analysis() -> None:
    before = {"src/a.py": b"def bad(", "other/b.py": b"\0"}
    after = {"src/a.py": b"pass", "src/c.py": b"\xff"}
    findings = cycle_findings(before, after, ["src"])
    assert len(findings) == 2
    assert all(f["check_id"] == "MAINTAINABILITY_IMPORT_PARSE_ERROR" for f in findings)
    assert all(f["severity"] == "stop_ship" for f in findings)
    assert "src/a.py:1" in findings[0]["message"] and "base" in findings[0]["message"]
    assert "src/c.py:1" in findings[1]["message"] and "working" in findings[1]["message"]


def test_every_three_module_graph_matches_explicit_cycles() -> None:
    edges = list(permutations("abc", 2))
    for mask in range(1 << len(edges)):
        imports = {edge for index, edge in enumerate(edges) if mask & (1 << index)}
        sources = {
            f"{name}.py": "".join(f"import {other}\n" for other in "abc" if (name, other) in imports).encode()
            for name in "abc"
        }
        pair = any((b, a) in imports for a, b in imports)
        triangle = any({(a, b), (b, c), (c, a)} <= imports for a, b, c in permutations("abc"))
        assert bool(cycle_findings({}, sources, ["."])) == (pair or triangle), imports
        assert cycle_findings(sources, sources, ["."]) == []
