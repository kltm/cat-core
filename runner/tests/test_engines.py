"""The engines that exist for trying the system: here, the one that only waits."""
from __future__ import annotations

from pathlib import Path

import pytest
from catcore.contracts import parse
from catcore.runner import engines

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples" / "valid"


def brief(time_s: int | None, *, limits: bool = True):  # type: ignore[no-untyped-def]
    made = parse((EXAMPLES / "brief.yaml").read_text(), "Brief")
    if not limits:
        return made.model_copy(update={"limits": None})
    kept = made.limits.model_copy(update={"time_s": time_s}) if made.limits is not None else None
    return made.model_copy(update={"limits": kept})


def test_the_engine_that_only_waits_does_so_for_a_quarter_of_its_briefs_time_and_ten_minutes_at_most() -> None:
    assert engines.slow_for(brief(None)) == 600 and engines.slow_for(brief(None, limits=False)) == 600
    assert engines.slow_for(brief(360)) == 90
    assert engines.slow_for(brief(1200)) == 300
    assert engines.slow_for(brief(7200)) == 600
    assert engines.slow_for(brief(2)) == 1
    waited: list[float] = []
    engine = engines.Engine("slow", sleep=waited.append)
    # It waits first, whatever its work then comes to (here the Brief names no page, which it then says).
    with pytest.raises(engines.EngineFailure):
        engine.work(brief(360), lambda url: "", "runs/r-0001-01")
    assert waited == [90]
