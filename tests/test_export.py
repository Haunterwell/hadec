import hashlib
import subprocess

import pytest

from hadec import export as mod
from hadec.cuts import Cut
from datetime import date

from hadec.export import MatchJob, export, export_matches, export_players, real_start
from hadec.matches import Match
from hadec.media import MediaError, ffprobe_json, find_tool, probe
from hadec.models import Kill

K = Kill(6.0, "ALECRIM", "MUSO", True, 5, 100)


def cut(a, b):
    return Cut(a, b, (K,))


def go(video, cuts, folder, clips=True, joined=False, cancelled=lambda: False):
    folder.mkdir(parents=True, exist_ok=True)
    return export(probe(video), cuts, "ALECRIM", folder, clips, joined, lambda p: None, cancelled)


def hashes(path):
    data = ffprobe_json(path, "-select_streams", "v:0", "-show_packets",
                        "-show_data_hash", "sha256")
    return [p["data_hash"] for p in data["packets"]]


def decodes(path):
    r = subprocess.run([str(find_tool("ffmpeg")), "-v", "error", "-i", str(path),
                        "-f", "null", "-"], capture_output=True)
    return r.returncode == 0 and not r.stderr


def test_lossless(sample_video, tmp_path):
    v = sample_video()
    clip = go(v, [cut(5.3, 11)], tmp_path / "o").files[0]
    source, got = hashes(v), hashes(clip)
    start = source.index(got[0])
    assert len(got) > 100 and source[start:start + len(got)] == got


def test_covers_request(sample_video, tmp_path):
    v = sample_video()
    r = go(v, [cut(5.3, 11)], tmp_path / "o")
    a, b = probe(v), probe(r.files[0])
    assert abs(real_start(a, cut(5.3, 11)) - 4) < 0.05
    assert 6.9 <= b.duration < 7.5
    assert (a.vcodec, a.width, a.height, a.acodec) == (b.vcodec, b.width, b.height, b.acodec)
    assert abs(a.fps - b.fps) < 0.5
    assert decodes(r.files[0]) and r.failures == [] and r.warnings == []


def test_exact_keyframe_start(sample_video, tmp_path):
    v = sample_video()
    clip = go(v, [cut(4, 8)], tmp_path / "o").files[0]
    assert 4 <= probe(clip).duration < 4.5


def test_whole_video_edges(sample_video, tmp_path):
    v = sample_video()
    r = go(v, [cut(0, 3), cut(27, probe(v).duration)], tmp_path / "o")
    assert len(r.files) == 2 and r.failures == []


def test_source_untouched(sample_video, tmp_path):
    v = sample_video()
    before = hashlib.sha256(v.read_bytes()).hexdigest()
    go(v, [cut(5, 8)], tmp_path / "o", joined=True)
    assert hashlib.sha256(v.read_bytes()).hexdigest() == before


def test_joined(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], tmp_path / "o", clips=False, joined=True)
    assert [f.name for f in r.files] == ["ALECRIM_todas.mp4"]
    assert abs(probe(r.files[0]).duration - 7) < 0.3 and decodes(r.files[0])


def test_joined_merges_after_keyframe(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(5.5, 8)], tmp_path / "o", clips=False, joined=True)
    assert abs(probe(r.files[0]).duration - 6) < 0.2


def test_both(sample_video, tmp_path):
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], tmp_path / "o", joined=True)
    assert len(r.files) == 3


def test_no_audio(sample_video, tmp_path):
    r = go(sample_video(audio=False), [cut(2, 5), cut(14, 18)], tmp_path / "o", joined=True)
    assert len(r.files) == 3 and r.failures == []


def test_odd_paths(sample_video, tmp_path):
    v = sample_video(name="vídeo d'água 100%.mp4")
    r = go(v, [cut(2, 5), cut(14, 18)], tmp_path / "São Paulo d'Ávila", joined=True)
    assert len(r.files) == 3 and r.failures == [] and all(f.exists() for f in r.files)


def test_never_overwrites(sample_video, tmp_path):
    v, o = sample_video(), tmp_path / "o"
    first = go(v, [cut(2, 5)], o).files[0]
    content = first.read_bytes()
    second = go(v, [cut(2, 5)], o).files[0]
    assert second.stem.endswith(" (2)") and first.read_bytes() == content


def test_one_failure_continues(sample_video, tmp_path, monkeypatch):
    real, calls = mod._copy, []

    def flaky(*a):
        calls.append(a)
        if len(calls) == 1:
            raise MediaError("falhou")
        return real(*a)

    monkeypatch.setattr(mod, "_copy", flaky)
    o = tmp_path / "o"
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], o)
    assert len(r.files) == 1 and len(r.failures) == 1 and "falhou" in str(r.failures[0][1])
    assert [p.name for p in o.iterdir()] == [r.files[0].name]


def test_low_disk_space(sample_video, tmp_path, monkeypatch):
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda p: (10, 10, 1000))
    o = tmp_path / "o"
    with pytest.raises(MediaError):
        go(sample_video(), [cut(2, 5)], o)
    assert list(o.iterdir()) == []


def test_missing_folder(sample_video, tmp_path):
    with pytest.raises(MediaError):
        export(probe(sample_video()), [cut(2, 5)], "F", tmp_path / "nada", True, False,
               lambda p: None, lambda: False)


def test_cancel_leaves_no_temporary(sample_video, tmp_path):
    o = tmp_path / "o"
    r = go(sample_video(), [cut(2, 5), cut(14, 18)], o, joined=True,
           cancelled=lambda: any(o.glob("*.mp4")))
    assert len(r.files) == 1 and [p.name for p in o.iterdir()] == [r.files[0].name]


def test_not_16_9_warns(sample_video, tmp_path):
    r = go(sample_video(size="640x480"), [cut(2, 5)], tmp_path / "o")
    out = probe(r.files[0])
    assert len(r.warnings) == 1 and (out.width, out.height) == (640, 480)


def test_truncated_output_is_a_failure(sample_video, tmp_path):
    r = go(sample_video(), [cut(28, 45)], tmp_path / "o")
    assert r.files == [] and len(r.failures) == 1


def _kill(t):
    return Kill(t, "ALECRIM", "MUSO", True, 3, 100.0)


def _jobs():
    return [MatchJob(Match(1, 2, 12, (0,)), [Cut(4, 8, (_kill(6),))]),
            MatchJob(Match(2, 16, 28, (1, 2)), [Cut(18, 22, (_kill(20),)), Cut(24, 27, (_kill(25),))])]


def test_export_matches_makes_one_folder_per_match(sample_video, tmp_path):
    info = probe(sample_video())
    out = tmp_path / "out"
    out.mkdir()
    seen = []
    r = export_matches(info, _jobs(), "ALECRIM", out, True, True, True, (1, 1), seen.append,
                       lambda: False, day=date(2026, 12, 2))
    assert not r.failures
    one, two = out / "Partida 1 - 02-12-2026", out / "Partida 2 - 02-12-2026"
    assert sorted(p.name for p in one.iterdir()) == [
        "ALECRIM_01_00h00m06s_MUSO.mp4", "ALECRIM_todas.mp4", "Partida 1 - completa.mp4"]
    assert sorted(p.name for p in two.iterdir()) == [
        "ALECRIM_01_00h00m20s_MUSO.mp4", "ALECRIM_02_00h00m25s_MUSO.mp4", "ALECRIM_todas.mp4",
        "Partida 2 - completa.mp4"]
    # começa no quadro-chave antes de 2 - 1 = 1 s (0 s) e vai até 12 + 1 s
    assert 12.9 <= probe(one / "Partida 1 - completa.mp4").duration <= 13.3
    assert len(r.files) == 7 and r.matches == 2
    assert seen == sorted(seen) and seen[-1] == 1.0


def test_export_matches_never_reuses_an_existing_folder(sample_video, tmp_path):
    info = probe(sample_video())
    old = tmp_path / "Partida 1 - 02-12-2026"
    old.mkdir()
    (old / "ALECRIM_01_00h00m06s_MUSO.mp4").write_bytes(b"antigo")
    export_matches(info, _jobs()[:1], "ALECRIM", tmp_path, True, False, False, (0, 0),
                   lambda p: None, lambda: False, day=date(2026, 12, 2), language="pt")
    assert (old / "ALECRIM_01_00h00m06s_MUSO.mp4").read_bytes() == b"antigo"
    assert (tmp_path / "Partida 1 - 02-12-2026 (2)" / "ALECRIM_01_00h00m06s_MUSO.mp4").is_file()


def test_export_matches_english_names(sample_video, tmp_path):
    info = probe(sample_video())
    r = export_matches(info, _jobs()[:1], "ALECRIM", tmp_path, False, False, True, (0, 0),
                       lambda p: None, lambda: False, day=date(2026, 12, 2), language="en")
    assert [p.relative_to(tmp_path).as_posix() for p in r.files] == [
        "Match 1 - 2026-12-02/Match 1 - full.mp4"]


def test_export_matches_cancel_stops_before_next_match(sample_video, tmp_path):
    info = probe(sample_video())
    stop = []
    export_matches(info, _jobs(), "ALECRIM", tmp_path, True, False, False, (0, 0),
                   lambda p: stop.append(1) if p >= 0.5 else None, lambda: bool(stop),
                   day=date(2026, 12, 2))
    assert (tmp_path / "Partida 1 - 02-12-2026").is_dir()
    assert not (tmp_path / "Partida 2 - 02-12-2026").exists()


# --- Campeonato: uma pasta por jogador ---

def pkill(t, player):
    return Kill(float(t), player, "PEDRA", True, 3, 100.0, player)


def by_player():
    return {"ALECRIM": [Cut(2, 6, (pkill(4, "ALECRIM"),))],
            "MUSO": [Cut(10, 14, (pkill(12, "MUSO"),))]}


def test_export_players(sample_video, tmp_path):
    info, seen = probe(sample_video()), []
    report = export_players(info, by_player(), tmp_path, True, False, seen.append, lambda: False)
    assert not report.failures
    assert sorted(p.relative_to(tmp_path).as_posix() for p in report.files) == [
        "ALECRIM/ALECRIM_01_00h00m04s_PEDRA.mp4", "MUSO/MUSO_01_00h00m12s_PEDRA.mp4"]
    assert seen == sorted(seen) and seen[-1] == 1.0


def test_joined_per_player(sample_video, tmp_path):
    report = export_players(probe(sample_video()), by_player(), tmp_path, False, True,
                            lambda p: None, lambda: False)
    assert sorted(p.relative_to(tmp_path).as_posix() for p in report.files) == [
        "ALECRIM/ALECRIM_todas.mp4", "MUSO/MUSO_todas.mp4"]


def test_existing_player_folder_is_reused(sample_video, tmp_path):
    (tmp_path / "ALECRIM").mkdir()
    (tmp_path / "ALECRIM" / "ALECRIM_01_00h00m04s_PEDRA.mp4").write_bytes(b"antigo")
    export_players(probe(sample_video()), {"ALECRIM": by_player()["ALECRIM"]}, tmp_path, True,
                   False, lambda p: None, lambda: False)
    assert (tmp_path / "ALECRIM" / "ALECRIM_01_00h00m04s_PEDRA.mp4").read_bytes() == b"antigo"
    assert len(list((tmp_path / "ALECRIM").iterdir())) == 2


def test_player_without_cuts_gets_no_folder(sample_video, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    export_players(probe(sample_video()), {"ALECRIM": by_player()["ALECRIM"], "MUSO": []},
                   out, True, False, lambda p: None, lambda: False)
    assert [p.name for p in out.iterdir()] == ["ALECRIM"]


def test_player_folder_is_safe(sample_video, tmp_path):
    cuts = {"CON": [Cut(2, 6, (pkill(4, "CON"),))], "A/B": [Cut(10, 14, (pkill(12, "A/B"),))]}
    report = export_players(probe(sample_video()), cuts, tmp_path, True, False,
                            lambda p: None, lambda: False)
    assert not report.failures and len(report.files) == 2
    assert all(p.parent.parent == tmp_path for p in report.files)
    assert sorted(p.parent.name for p in report.files) == ["A_B", "CON_"]


def test_players_low_disk_space(sample_video, tmp_path, monkeypatch):
    monkeypatch.setattr(mod.shutil, "disk_usage", lambda p: (0, 0, 10))
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(MediaError) as e:
        export_players(probe(sample_video()), by_player(), out, True, False,
                       lambda p: None, lambda: False)
    assert e.value.code == "disk_space" and not list(out.iterdir())


def test_players_inside_matches(sample_video, tmp_path):
    info = probe(sample_video())
    jobs = [MatchJob(Match(1, 2, 12, (0,)), [], {"ALECRIM": [Cut(4, 8, (pkill(6, "ALECRIM"),))]}),
            MatchJob(Match(2, 16, 28, (1, 2)), [],
                     {"ALECRIM": [Cut(18, 22, (pkill(20, "ALECRIM"),))],
                      "MUSO": [Cut(24, 27, (pkill(25, "MUSO"),))]})]
    r = export_matches(info, jobs, "ALECRIM", tmp_path, True, False, True, (0, 0),
                       lambda p: None, lambda: False, day=date(2026, 12, 2))
    assert not r.failures and r.matches == 2
    assert sorted(p.relative_to(tmp_path).as_posix() for p in r.files) == [
        "Partida 1 - 02-12-2026/ALECRIM/ALECRIM_01_00h00m06s_PEDRA.mp4",
        "Partida 1 - 02-12-2026/Partida 1 - completa.mp4",
        "Partida 2 - 02-12-2026/ALECRIM/ALECRIM_01_00h00m20s_PEDRA.mp4",
        "Partida 2 - 02-12-2026/MUSO/MUSO_01_00h00m25s_PEDRA.mp4",
        "Partida 2 - 02-12-2026/Partida 2 - completa.mp4"]
