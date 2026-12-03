"""Enumerate every family/parameter shape whose resolution differs between two checkouts.

Run with PYTHONPATH pointing at one checkout's packages/engine/src, write JSON, repeat for the
other, then diff. Used to list behaviour changes honestly in the bore-fix report.
"""
from __future__ import annotations

import json
import sys

from kimcad.ir import DesignPlan
from kimcad.templates import default_registry, derive_values


def main() -> None:
    out: dict[str, dict[str, object]] = {}
    for fam in default_registry().families():
        cases: dict[str, object] = {}

        def rec(name: str, dims: dict[str, float]) -> None:
            plan = DesignPlan(object_type=fam.object_types[0], summary="s", dimensions=dims)
            try:
                values = derive_values(fam, plan)
                cases[name] = {k: round(v, 4) for k, v in values.items()}
            except Exception as e:  # noqa: BLE001 - the exception TYPE is the datum
                cases[name] = f"{type(e).__name__}: {e}"

        rec("defaults", {})
        for p in fam.params:
            key = p.dim_keys[0] if p.dim_keys else p.name
            for tag, value in (("min", p.min), ("max", p.max), ("over", p.max * 2)):
                rec(f"{p.name}={tag}:{value}", {key: value})
        rec("allmax", {p.dim_keys[0]: p.max for p in fam.params if p.dim_keys})
        rec("allmin", {p.dim_keys[0]: p.min for p in fam.params if p.dim_keys})
        out[fam.name] = cases
    json.dump(out, sys.stdout, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
