from hadec.tracker import Tracker


def run(*frames):
    t = Tracker()
    for time, seen in frames:
        t.add(time, seen)
    return t.kills()


def test_same_line_once():
    k = run((10, [("F", "MUSO", 100)]), (10.5, [("F", "MLISO", 95)]), (11, [("F", "MUSO", 100)]))
    assert len(k) == 1 and k[0].time == 10 and k[0].confirmed and k[0].target == "MUSO"
    assert k[0].frames == 3 and k[0].score == 100


def test_one_frame_is_doubtful():
    assert not run((10, [("F", "MUSO", 100)]))[0].confirmed


def test_weak_match_is_doubtful():
    assert not run((10, [("F", "MUSO", 82)]), (10.5, [("F", "MUSO", 82)]))[0].confirmed


def test_similar_victims_same_frame():
    s = [("F", "TINI", 100), ("F", "TINO", 100)]
    assert sorted(x.target for x in run((10, s), (10.5, s))) == ["TINI", "TINO"]


def test_different_victims_in_sequence():
    k = run((10, [("F", "MUSO", 100)]),
            (12, [("F", "MUSO", 100), ("F", "PAPAIA", 100)]),
            (14, [("F", "PAPAIA", 100)]))
    assert [(x.time, x.target, x.confirmed) for x in k] == [
        (10, "MUSO", True), (12, "PAPAIA", True)]


def test_window():
    a = [("F", "MUSO", 100)]
    assert len(run((10, a), (19.9, a))) == 1
    assert len(run((10, a), (20.5, a))) == 2
