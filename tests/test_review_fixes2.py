"""Regressões da revisão final da interface (parte sem Qt)."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from hadec import settings as store
from hadec.analyze import Result
from hadec.cuts import plan_cuts
from hadec.export import export
from hadec.media import MediaError, probe
from hadec.models import Kill, Region, VideoInfo
from hadec.session import Session
from hadec.settings import Profile, Settings


def kill(t):
    return Kill(float(t), "ALECRIM", "MUSO", True, 5, 100.0)


@pytest.fixture
def session(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    video = tmp_path / "vod.mp4"
    video.write_bytes(b"x")
    s = Session(replace(Settings.defaults(), output=tmp_path))
    s.set_video(VideoInfo(video, 100.0, 1920, 1080, 60.0, "h264", "aac"))
    s.nickname, s.region = "ALECRIM", Region(0, .1, .2, .2)
    s.set_result(Result([kill(20), kill(70)], True, [], []))
    return s


# I3
def test_default_sweep_keeps_individual_seconds(session):
    session.adjust(session.items[0], "before", 6.0)
    for v in (7.0, 6.0, 5.0, 4.0):
        session.set_seconds(v, 4.0)
    assert [i.before for i in session.items] == [6.0, 4.0]


def test_individual_seconds_survive_reopening(session):
    session.adjust(session.items[0], "after", 1.0)
    again = Session.open(session.save(), session.settings)
    again.set_seconds(8.0, 1.0)
    again.set_seconds(8.0, 9.0)
    assert [i.after for i in again.items] == [1.0, 9.0]


# I1
def test_edited(session):
    assert not session.edited()
    session.adjust(session.items[0], "before", 6.0)
    assert session.edited()


def test_edited_by_mark_or_manual(session):
    session.items[0].selected = False
    assert session.edited()
    session.items[0].selected = True
    item = session.add_manual(5)
    assert session.edited()
    session.remove_manual(item)
    assert not session.edited()


def test_each_player_and_range_has_a_file(session):
    first = session.save()
    session.nickname = "OUTRO"
    session.set_result(Result([], True, [], []))
    second = session.save()
    session.start = 10.0
    session.set_result(Result([], True, [], []))
    third = session.save()
    assert len({first, second, third}) == 3 and first.exists()


def test_nickname_change_does_not_move_the_file(session):
    first = session.save()
    session.nickname = "OUTRO"
    assert session.save() == first


# I6
def test_bad_profile_does_not_erase_others(tmp_path):
    p = tmp_path / "settings.json"
    good = Profile("A", "NA", [], 80.0, None, 8.0, 4.0)
    store.save(p, replace(Settings.defaults(), profiles=[good, replace(good, name="B", tolerance=49.0)]))
    original = p.read_text(encoding="utf-8")
    s, restored = store.load(p)
    assert s.profiles == [good] and restored
    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == original


def test_unreadable_settings_are_not_replaced(tmp_path):
    p = tmp_path / "settings.json"
    p.mkdir()  # abrir dá erro de permissão
    with pytest.raises(OSError):
        store.load(p, attempts=1)


def test_copy_failure_is_reported(tmp_path, monkeypatch):
    p = tmp_path / "settings.json"
    p.write_text("{", encoding="utf-8")

    def fail(*a):
        raise PermissionError

    monkeypatch.setattr(store.shutil, "copyfile", fail)
    with pytest.raises(OSError):
        store.load(p)


# M12
@pytest.mark.parametrize("content", ['{"version": 1, "before": ' + "9" * 400 + "}",
                                     "[" * 200000])
def test_odd_json(tmp_path, content):
    p = tmp_path / "settings.json"
    p.write_text(content, encoding="utf-8")
    assert store.load(p) == (Settings.defaults(), True)


@pytest.mark.parametrize("output", ["", "pasta"])
def test_output_must_be_absolute(tmp_path, output):
    p = tmp_path / "settings.json"
    p.write_text(json.dumps({"version": 1, "output": output}), encoding="utf-8")
    assert store.load(p)[0].output is None


# M7
def test_last_fields_are_kept(tmp_path):
    p = tmp_path / "settings.json"
    s = replace(Settings.defaults(), last=Profile("x", "NICK", [], 77.0, Region(0, 0, .5, .5), 1.0, 2.0))
    store.save(p, s)
    assert store.load(p) == (s, False)


# I7
def broken(path, *keys, value):
    data = json.loads(path.read_text(encoding="utf-8"))
    at = data
    for k in keys[:-1]:
        at = at[k]
    at[keys[-1]] = value
    path.write_text(json.dumps(data), encoding="utf-8")


@pytest.mark.parametrize("keys, value", [
    (("items", 0, "before"), 100), (("items", 0, "before"), "x"), (("items", 0, "selected"), 1),
    (("items", 0, "kill", "time"), "5"), (("items", 0, "kill", "time"), float("nan")),
    (("items", 0, "kill", "time"), -1), (("items", 0, "kill", "time"), 500),
    (("items", 0, "kill", "target"), 4), (("items", 0), 3), (("items",), {}),
    (("project", "video", "duration"), "x"), (("project", "video", "width"), 0),
    (("project", "video", "path"), ""), (("project", "options", "names"), []),
    (("project", "options", "names"), [3]), (("project", "options", "start"), 99999),
    (("project", "options", "tolerance"), "x"), (("project", "result", "completed"), "sim"),
    (("project", "result", "kills", 0, "score"), None), (("profile", "nickname"), 7),
    (("profile", "region"), {"x": 5, "y": 0, "w": 1, "h": 1}), (("profile", "aliases"), "x"),
    (("profile", "before"), -3), (("project",), [])])
def test_malformed_session(session, keys, value):
    path = session.save()
    broken(path, *keys, value=value)
    with pytest.raises(MediaError) as e:
        Session.open(path, session.settings)
    assert e.value.code == "bad_project"


def test_unmodified_session_opens(session):
    path = session.save()
    assert Session.open(path, session.settings).items == session.items


def test_range_is_restored(session):
    session.start, session.end = 10.0, 90.0
    session.set_result(Result([kill(20)], True, [], []))
    again = Session.open(session.save(), session.settings)
    assert (again.start, again.end) == (10.0, 90.0)


# M8
def test_joined_export_reports_parts(tmp_path, sample_video):
    info = probe(sample_video())
    cuts = plan_cuts([(kill(t), 1, 1) for t in (3, 9, 15, 21)], info.duration, True)
    seen = []
    export(info, cuts, "F", tmp_path, False, True, seen.append, lambda: False)
    assert len([p for p in seen if 0 < p < 1]) >= 3 and seen[-1] == 1.0 and seen == sorted(seen)


def test_joined_export_stops_before_joining(tmp_path, sample_video):
    info = probe(sample_video())
    cuts = plan_cuts([(kill(t), 1, 1) for t in (3, 9)], info.duration, True)
    out = tmp_path / "o"
    out.mkdir()
    seen = []
    r = export(info, cuts, "F", out, False, True, seen.append, lambda: len(seen) >= 2)
    assert r.files == [] and list(out.iterdir()) == []


# M10
def test_quick_check_does_not_write(session, monkeypatch):
    calls = []
    monkeypatch.setattr("hadec.session.can_write", lambda p: calls.append(p) or False)
    assert session.problems() == ["output_not_writable"] and len(calls) == 1
    assert session.problems(quick=True) == ["output_not_writable"] and len(calls) == 1
    assert Path(calls[0]) == session.settings.output
