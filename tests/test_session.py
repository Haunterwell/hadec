import json
import subprocess
import sys
from dataclasses import replace

import pytest

from hadec.analyze import Result
from hadec.matches import CLOCK, CODE, MatchArea
from hadec.media import MediaError, probe
from hadec.models import Kill, Notice, Region, VideoInfo
from hadec.session import Session
from hadec.settings import Profile, Settings


def kill(t, ok=True, target="MUSO"):
    return Kill(float(t), "ALECRIM", target, ok, 5, 100.0)


@pytest.fixture
def session(tmp_path):
    video = tmp_path / "minha vod.mp4"
    video.write_bytes(b"x")
    s = Session(replace(Settings.defaults(), output=tmp_path))
    s.set_video(VideoInfo(video, 100.0, 1920, 1080, 60.0, "h264", "aac"))
    s.nickname, s.region = "ALECRIM", Region(0, .1, .2, .2)
    return s


def test_ready(session):
    assert session.problems() == []
    o = session.options()
    assert (o.names, o.start, o.end) == (["ALECRIM"], 0.0, 100.0)


def test_each_problem(session, tmp_path, monkeypatch):
    assert Session(Settings.defaults()).problems() == [
        "no_video", "no_nickname", "no_region", "no_output"]
    session.nickname = "  "
    assert session.problems() == ["no_nickname"]
    session.nickname, session.region = "F", None
    assert session.problems() == ["no_region"]
    session.region = Region(0, 0, 1, 1)
    session.start, session.end = 50.0, 50.0
    assert session.problems() == ["bad_range"]
    session.start, session.end = 0.0, 100.0
    session.settings = replace(session.settings, output=tmp_path / "nada")
    assert session.problems() == ["no_output"]
    session.settings = replace(session.settings, output=tmp_path)
    monkeypatch.setattr("hadec.session.can_write", lambda p: False)
    assert session.problems() == ["output_not_writable"]


def test_deleted_video_is_a_problem(session):
    session.video.path.unlink()
    assert session.problems() == ["no_video"]


def test_aliases_are_cleaned(session):
    session.aliases = [" A ", "", "ALECRIM"]
    assert session.options().names == ["ALECRIM", "A"]


def test_selection(session):
    session.set_result(Result([kill(20), kill(40, False), kill(70)], True, [], []))
    assert [i.selected for i in session.items] == [True, False, True]
    assert [(i.before, i.after) for i in session.items] == [(8.0, 4.0)] * 3
    assert len(session.select("all")) == 3
    assert [i.kill.time for i in session.select("confirmed")] == [20, 70]
    session.items[0].selected = False
    assert [i.kill.time for i in session.select("marked")] == [70]


def test_seconds_change_one_cut(session):
    session.set_result(Result([kill(20), kill(70)], True, [], []))
    session.items[0].before = 2.0
    assert [(c.start, c.end) for c in session.cuts(session.items)] == [(18, 24), (62, 74)]


def test_clip_count(session):
    session.set_result(Result([kill(20), kill(25), kill(70, False)], True, [], []))
    assert session.clip_count("all") == 2 and session.clip_count("confirmed") == 1
    session.settings = replace(session.settings, merge=False)
    assert session.clip_count("all") == 3


def test_manual(session):
    session.set_result(Result([kill(20)], True, [], []))
    a, b = session.add_manual(2.0), session.add_manual(500.0)
    assert [i.kill.time for i in session.items] == [2, 20, 100]
    assert a.selected and a.manual and a.kill.target == "" and a.kill.confirmed
    assert [(c.start, c.end) for c in session.cuts([a, b])] == [(0, 6), (92, 100)]
    session.remove_manual(a)
    assert a not in session.items
    with pytest.raises(ValueError):
        session.remove_manual(session.items[0])


def test_output_folder(session, tmp_path):
    assert session.output_folder() == tmp_path
    session.settings = replace(session.settings, subfolder=True)
    assert session.output_folder() == tmp_path / "minha vod"
    assert not (tmp_path / "minha vod").exists()


def test_profile(session):
    p = Profile("P", "NICK", ["N2"], 90.0, Region(0, 0, .5, .5), 1.0, 2.0)
    session.apply_profile(p)
    assert session.to_profile("P") == p
    session.set_result(Result([kill(20)], True, [], []))
    assert (session.items[0].before, session.items[0].after) == (1.0, 2.0)


def test_save_and_open(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.set_result(Result([kill(20), kill(40, False)], False, [Notice("damaged", "m", {})], []))
    session.items[0].before, session.items[0].selected = 1.5, False
    session.add_manual(60.0)
    path = session.save()
    assert path.parent == tmp_path / "ap" / "HADEC" / "analises"
    assert path.name.startswith("minha vod-") and len(path.stem) == len("minha vod-") + 8
    again = Session.open(path, session.settings)
    assert again.items == session.items and again.result == session.result
    assert (again.nickname, again.region, again.video) == (
        session.nickname, session.region, session.video)
    assert again.save() == path


def test_names_do_not_collide(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.set_result(Result([], True, [], []))
    first = session.save()
    other = tmp_path / "outra" / "minha vod.mp4"
    other.parent.mkdir()
    other.write_bytes(b"x")
    session.set_video(replace(session.video, path=other))
    session.set_result(Result([], True, [], []))
    assert session.save() != first


def test_moved_video(session, tmp_path, monkeypatch, sample_video):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.set_video(probe(sample_video()))
    session.set_result(Result([kill(20)], True, [], []))
    session.items[0].before = 3.0
    path = session.save()
    moved = tmp_path / "movida.mp4"
    session.video.path.rename(moved)
    again = Session.open(path, session.settings)
    assert again.video_missing()
    with pytest.raises(MediaError) as e:
        again.relocate(replace(probe(moved), duration=40.0))
    assert e.value.code == "wrong_video" and again.video_missing()
    again.relocate(probe(moved))
    assert not again.video_missing() and again.items[0].before == 3.0


@pytest.mark.parametrize("content", ["{", "{}", '{"version": 9}'])
def test_open_bad_file(tmp_path, content):
    p = tmp_path / "x.json"
    p.write_text(content, encoding="utf-8")
    with pytest.raises(MediaError) as e:
        Session.open(p, Settings.defaults())
    assert e.value.code == "bad_project"


def test_new_video_discards_result(session):
    session.set_result(Result([kill(20)], True, [], []))
    session.set_video(replace(session.video, duration=50.0))
    assert session.result is None and session.items == [] and session.end == 50.0


def test_no_qt():
    code = "import sys, hadec.session, hadec.i18n; assert 'PySide6' not in sys.modules"
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0


def test_new_seconds_reach_untouched_items(session):
    session.set_result(Result([kill(20), kill(70)], True, [], []))
    session.adjust(session.items[0], "before", 2.0)
    session.set_seconds(5.0, 1.0)
    assert [(i.before, i.after) for i in session.items] == [(2.0, 1.0), (5.0, 1.0)]
    session.apply_profile(Profile("P", "N", [], 90.0, None, 6.0, 1.5))
    assert [(i.before, i.after) for i in session.items] == [(2.0, 1.5), (6.0, 1.5)]


def test_split_without_area_is_a_problem(session):
    session.split = True
    assert "no_match_area" in session.problems()
    session.match_area = MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1))
    assert session.problems() == []


def test_profile_carries_split_and_area(session):
    area = MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1))
    p = Profile("P", "NICK", [], 90.0, Region(0, 0, .5, .5), 1.0, 2.0, True, area)
    session.apply_profile(p)
    assert (session.split, session.match_area) == (True, area)
    assert session.to_profile("P") == p


def test_match_jobs_never_merge_across_matches(session):
    session.set_video(replace(session.video, duration=3600.0))
    session.set_result(Result([kill(1795), kill(1805), kill(2500)], True, [], []))

    def look(t):
        return int(t) if t <= 1800 else (int(t - 1801) if t >= 1801 else None)

    jobs = session.match_jobs(session.items, look, CLOCK, lambda: False)
    assert [j.match.number for j in jobs] == [1, 2]
    assert [[c.kills[0].time for c in j.cuts] for j in jobs] == [[1795.0], [1805.0, 2500.0]]


def test_match_jobs_without_matches_is_empty(session):
    session.set_result(Result([kill(20)], True, [], []))
    assert session.match_jobs(session.items, lambda t: None, CLOCK, lambda: False) == []


def test_saved_analysis_keeps_split_and_area(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.split, session.match_area = True, MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1))
    session.set_result(Result([kill(20)], True, [], []))
    again = Session.open(session.save(), session.settings)
    assert (again.split, again.match_area) == (True, session.match_area)


def pk(t, p):
    return Kill(float(t), p, "X", True, 5, 100.0, player=p)


def test_parse_players():
    from hadec.session import parse_players, players_text
    assert parse_players(" ALECRIM, ALECR1M \n\nMUSO,\n") == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    assert parse_players(players_text([["A", "B"], ["C"]])) == [["A", "B"], ["C"]]


def test_championship_problems(session):
    session.championship, session.nickname = True, ""
    assert "no_players" in session.problems() and "no_nickname" not in session.problems()
    session.players = [["ALECRIM"], ["alecrím"]]
    assert "duplicate_player" in session.problems()
    session.players = [["ALECRIM"], ["MUSO", "alecrim"]]
    assert "duplicate_player" in session.problems()
    session.players = [["ALECRIM"], ["MUSO"]]
    assert session.problems() == []


def test_same_folder_blocks(session):
    session.championship, session.players = True, [["A/B"], ["A_B"]]
    assert "duplicate_player" in session.problems()


def test_championship_options(session):
    session.championship, session.players = True, [["ALECRIM", "ALECR1M"], ["MUSO"]]
    o = session.options()
    assert o.names == ["ALECRIM", "MUSO"] and o.players == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    session.championship = False
    assert session.options().players == []


def test_profile_keeps_championship(session):
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    p = session.to_profile("Copa")
    other = Session(session.settings)
    other.apply_profile(p)
    assert (other.championship, other.players) == (True, [["ALECRIM"], ["MUSO"]])


def championship(session):
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    session.set_result(Result([pk(10, "ALECRIM"), pk(11, "MUSO"), pk(35, "ALECRIM")], True, [], []))


def test_player_cuts(session):
    championship(session)
    assert session.by_player()
    cuts = session.player_cuts(session.items)
    assert {p: len(c) for p, c in cuts.items()} == {"ALECRIM": 1, "MUSO": 1}
    assert session.clip_count("all") == 2


def test_by_player_follows_the_analysis(session):
    championship(session)
    session.championship = False  # mudar a tela não muda a análise feita
    assert session.by_player()


def test_unselected_kill_does_not_break_chain(session):
    championship(session)
    session.items[2].selected = False
    assert [len(c.kills) for c in session.player_cuts(session.select("marked"))["ALECRIM"]] == [1]


def test_championship_round_trip(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    championship(session)
    again = Session.open(session.save(), session.settings)
    assert again.analyzed.players == [["ALECRIM"], ["MUSO"]] and again.by_player()
    assert [i.kill.player for i in again.items] == ["ALECRIM", "MUSO", "ALECRIM"]
    assert (again.championship, again.players) == (True, [["ALECRIM"], ["MUSO"]])


def test_old_files_open(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.set_result(Result([kill(20)], True, [], []))
    path = session.save()
    data = json.loads(path.read_text(encoding="utf-8"))
    del data["profile"]["championship"], data["profile"]["players"]
    del data["project"]["options"]["players"]
    path.write_text(json.dumps(data), encoding="utf-8")
    again = Session.open(path, session.settings)
    assert not again.by_player() and not again.championship and again.players == []


def test_match_jobs_by_player(session):
    session.set_video(replace(session.video, duration=3600.0))
    session.championship, session.players = True, [["ALECRIM"], ["MUSO"]]
    session.set_result(Result([pk(1790, "ALECRIM"), pk(1810, "ALECRIM"), pk(1812, "MUSO")],
                              True, [], []))

    def look(t):
        return int(t) if t <= 1800 else (int(t - 1801) if t >= 1801 else None)

    jobs = session.match_jobs(session.items, look, CLOCK, lambda: False)
    assert [{p: [c.kills[0].time for c in cs] for p, cs in j.players.items()} for j in jobs] == [
        {"ALECRIM": [1790.0]}, {"ALECRIM": [1810.0], "MUSO": [1812.0]}]


def test_add_manual_player(session):
    championship(session)
    assert session.add_manual(5, "MUSO").kill.player == "MUSO"
    assert session.add_manual(6).kill.player == session.player


def test_championship_file_does_not_overwrite_others(session, tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "ap"))
    session.nickname = "ALECRIM"
    session.set_result(Result([pk(10, "ALECRIM")], True, [], []))
    normal = session.file()
    championship(session)
    first = session.file()
    session.players = [["ALECRIM"], ["PAPAIA"]]
    session.set_result(Result([pk(10, "ALECRIM")], True, [], []))
    assert len({normal, first, session.file()}) == 3
