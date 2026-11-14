import pytest

from arena.metrics import call_metrics, percentile
from arena.transcript import Transcript, Turn
from tests.test_transcript import fixture_transcript


def test_fixture_metrics():
    m = call_metrics(fixture_transcript(), started_at=100.0, ended_at=109.3)
    assert m.response_gaps_ms == [1100]
    assert (m.response_gap_p50_ms, m.response_gap_p95_ms) == (1100, 1100)
    assert (m.agent_turns, m.caller_turns, m.talk_over_count) == (2, 1, 0)
    assert m.talk_ratio == 0.82            # agent 3.5 s + 2.1 s, caller 1.2 s
    assert m.call_seconds == pytest.approx(9.3)


def test_talk_over_threshold():
    turns = [Turn(0, "caller", "a", 0.0, 2.0, False), Turn(1, "agent", "b", 1.65, 3.0, False),
             Turn(2, "caller", "c", 3.5, 5.0, False), Turn(3, "agent", "d", 4.9, 6.0, False)]
    m = call_metrics(Transcript("c", turns, "timeout"), 0.0, 6.0)
    assert m.response_gaps_ms == [-350, -100] and m.talk_over_count == 1


def test_percentile_nearest_rank():
    assert percentile([100, 200, 300, 400], 50) == 200
    assert percentile([100, 200, 300, 400], 95) == 400
    assert percentile([], 50) is None
