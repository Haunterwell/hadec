import subprocess
from datetime import date
from pathlib import Path

import cv2
import numpy as np
import pytest

from hadec.analyze import Options, Result
from hadec.cli import main, summary
from hadec.media import find_tool, probe
from hadec.models import Kill, Region
from hadec.project import load_project, save_project


def kill(t, ok=True, target="MUSO"):
    return Kill(t, "ALECRIM", target, ok, 5, 100)


def test_summary():
    kills = [kill(i) for i in range(12)] + [kill(50, False), kill(60, False)]
    assert summary("ALECRIM", kills, 13, True) == (
        "ALECRIM fez 14 kills: 12 confirmadas e 2 duvidosas (13 clipes).")
    assert summary("ALECRIM", [kill(1)], 1, True) == (
        "ALECRIM fez 1 kill: 1 confirmada e 0 duvidosas (1 clipe).")
    assert summary("ALECRIM", [kill(1)], 1, False).endswith(" Contagem parcial.")


@pytest.fixture
def project(sample_video, tmp_path):
    def make(kills):
        video = sample_video()
        path = tmp_path / "p.json"
        options = Options(["ALECRIM"], Region(0, 0, 1, 1), 0, 30, 2, 80, [])
        save_project(path, probe(video), options, Result(kills, True, [], []))
        out = tmp_path / "saida"
        out.mkdir()
        return path, out

    return make


def answer(monkeypatch, *replies):
    it = iter(replies)

    def fake(prompt=""):
        try:
            return next(it)
        except StopIteration:
            raise EOFError from None

    monkeypatch.setattr("builtins.input", fake)


THREE = [kill(6, target="A"), kill(16, False, "B"), kill(26, target="C")]


@pytest.mark.parametrize("replies, targets", [
    (["n"], []),
    (["t"], ["A", "B", "C"]),
    (["c"], ["A", "C"]),
    (["e", "2"], ["B"]),
    (["e", "1, 3"], ["A", "C"]),
    (["x", "t"], ["A", "B", "C"]),
    (["e", "9", "n"], []),
    ([], []),
])
def test_question(project, monkeypatch, replies, targets):
    path, out = project(THREE)
    answer(monkeypatch, *replies)
    args = ["export", str(path), "--out", str(out), "--before", "2", "--after", "1"]
    assert main(args) == 0
    assert sorted(p.stem.split("_")[-1] for p in out.iterdir()) == targets


def test_yes_does_not_ask(project, monkeypatch):
    path, out = project(THREE)
    answer(monkeypatch)
    assert main(["export", str(path), "--out", str(out), "--before", "2", "--after", "1",
                 "--yes", "confirmed"]) == 0
    assert len(list(out.iterdir())) == 2


def test_no_kills_does_not_ask(project, monkeypatch, capsys):
    path, out = project([])
    monkeypatch.setattr("builtins.input", lambda *_: pytest.fail("não deve perguntar"))
    assert main(["export", str(path), "--out", str(out)]) == 0
    assert "Nenhuma kill" in capsys.readouterr().out


def test_missing_name():
    with pytest.raises(SystemExit) as e:
        main(["analyze", "x.mp4"])
    assert e.value.code == 2


def test_missing_folder(project, tmp_path, capsys):
    path, _ = project(THREE)
    assert main(["export", str(path), "--out", str(tmp_path / "nada"), "--yes", "all"]) == 1
    assert "pasta" in capsys.readouterr().err


def test_seconds_out_of_range(project, capsys):
    path, out = project(THREE)
    assert main(["export", str(path), "--out", str(out), "--before", "90", "--yes", "all"]) == 1
    assert "60" in capsys.readouterr().err


def feed_video(path: Path) -> Path:
    cmd = [str(find_tool("ffmpeg")), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", "1280x720", "-r", "30", "-i", "-", "-c:v", "libopenh264", "-b:v", "3M",
           "-g", "60", "-force_key_frames", "expr:gte(t,n_forced*2)", "-pix_fmt", "yuv420p",
           str(path)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    plain = np.full((720, 1280, 3), 40, np.uint8)
    feed = plain.copy()
    for text, x in (("ALECRIM", 32), ("MUSO", 160)):
        cv2.putText(feed, text, (x, 160), cv2.FONT_HERSHEY_SIMPLEX, .5, (255,) * 3, 1)
    for n in range(900):
        p.stdin.write((feed if 10 <= n / 30 < 14 else plain).tobytes())
    p.stdin.close()
    assert p.wait() == 0
    return path


def test_full_cycle(tmp_path, capsys):
    video, project, out = feed_video(tmp_path / "v.mp4"), tmp_path / "p.json", tmp_path / "o"
    out.mkdir()
    assert main(["analyze", str(video), "--name", "Alecrim", "--region", "0,0.15,0.3,0.2",
                 "--project", str(project)]) == 0
    kills = load_project(project)[2].kills
    assert len(kills) == 1 and kills[0].confirmed and abs(kills[0].time - 10) < 0.3
    assert "fez 1 kill" in capsys.readouterr().out
    assert main(["export", str(project), "--out", str(out), "--yes", "all"]) == 0
    files = list(out.iterdir())
    assert [f.name for f in files] == ["Alecrim_01_00h00m10s_MUSO.mp4"]
    assert probe(files[0]).duration >= 11.9


def test_frame_command(tmp_path, capsys):
    video = feed_video(tmp_path / "v.mp4")
    assert main(["test-frame", str(video), "--at", "12", "--region", "0,0.15,0.3,0.2",
                 "--name", "ALECRIM"]) == 0
    assert "ALECRIM -> MUSO: kill" in capsys.readouterr().out


def _fake_matches(monkeypatch):
    def look(t):  # vídeo de 30 s: códigos, porque o relógio pede partidas longas
        if t <= 12:
            return "1977254"
        return "1980001" if t >= 14 else None
    monkeypatch.setattr("hadec.cli._match_reader", lambda: None)
    monkeypatch.setattr("hadec.cli.video_look", lambda info, area, reader: look)


def test_export_split_by_match(project, monkeypatch):
    _fake_matches(monkeypatch)
    path, out = project([kill(5.0), kill(20.0)])
    assert main(["export", str(path), "--out", str(out), "--before", "2", "--after", "1",
                 "--yes", "all", "--partidas", "codigo", "--area-partida", "0.8,0.9,0.2,0.1",
                 "--partida-inteira"]) == 0
    day = date.today().strftime("%d-%m-%Y")
    one, two = out / f"Partida 1 - {day}", out / f"Partida 2 - {day}"
    assert sorted(p.name for p in one.iterdir()) == [
        "ALECRIM_01_00h00m05s_MUSO.mp4", "Partida 1 - completa.mp4"]
    assert sorted(p.name for p in two.iterdir()) == [
        "ALECRIM_01_00h00m20s_MUSO.mp4", "Partida 2 - completa.mp4"]


def test_export_split_without_matches_warns(project, monkeypatch, capsys):
    monkeypatch.setattr("hadec.cli._match_reader", lambda: None)
    monkeypatch.setattr("hadec.cli.video_look", lambda info, area, reader: lambda t: None)
    path, out = project([kill(5.0)])
    assert main(["export", str(path), "--out", str(out), "--yes", "all",
                 "--partidas", "codigo", "--area-partida", "0.8,0.9,0.2,0.1"]) == 0
    assert "Não achei o relógio" in capsys.readouterr().err
    assert [p.name for p in out.iterdir()] == ["ALECRIM_01_00h00m05s_MUSO.mp4"]


def test_split_needs_an_area(project, capsys):
    path, out = project([kill(5.0)])
    with pytest.raises(SystemExit):
        main(["export", str(path), "--out", str(out), "--yes", "all", "--partidas", "relogio"])


def test_whole_match_needs_split(project, capsys):
    path, out = project([kill(5.0)])
    with pytest.raises(SystemExit):
        main(["export", str(path), "--out", str(out), "--yes", "all", "--partida-inteira"])


def test_cli_jogador(tmp_path, capsys):
    video, project = feed_video(tmp_path / "v.mp4"), tmp_path / "p.json"
    assert main(["analyze", str(video), "--jogador", "ALECRIM,ALECR1M", "--jogador", "MUSO",
                 "--region", "0,0.15,0.3,0.2", "--project", str(project)]) == 0
    _, options, result = load_project(project)
    assert options.players == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    assert [k.player for k in result.kills] == ["ALECRIM"]
    assert "ALECRIM 1 kill (1 clipe)." in capsys.readouterr().out


@pytest.mark.parametrize("args", [
    ["--name", "ALECRIM", "--jogador", "MUSO"],
    [],
    ["--jogador", "ALECRIM", "--jogador", "alecrim"],
])
def test_cli_jogador_errors(args):
    with pytest.raises(SystemExit) as e:
        main(["analyze", "x.mp4", "--region", "0,0,1,1", "--project", "p.json", *args])
    assert e.value.code == 2


def test_export_by_player(sample_video, tmp_path, capsys):
    video, path, out = sample_video(), tmp_path / "p.json", tmp_path / "saida"
    out.mkdir()
    options = Options(["ALECRIM", "MUSO"], Region(0, 0, 1, 1), 0, 30, 2, 80, [],
                      [["ALECRIM"], ["MUSO"]])
    kills = [Kill(5.0, "ALECRIM", "PEDRA", True, 5, 100, "ALECRIM"),
             Kill(20.0, "ALECRIM", "PEDRA", True, 5, 100, "ALECRIM"),
             Kill(8.0, "MUSO", "PEDRA", True, 5, 100, "MUSO")]
    save_project(path, probe(video), options, Result(kills, True, [], []))
    assert main(["export", str(path), "--out", str(out), "--yes", "all", "--before", "2",
                 "--after", "1"]) == 0
    assert sorted(p.relative_to(out).as_posix() for p in out.rglob("*.mp4")) == [
        "ALECRIM/ALECRIM_01_00h00m05s_2kills.mp4", "MUSO/MUSO_01_00h00m08s_PEDRA.mp4"]
    assert "ALECRIM 2 kills, MUSO 1 (2 clipes)." in capsys.readouterr().out
