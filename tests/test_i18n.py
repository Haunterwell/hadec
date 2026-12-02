import re
import string
from pathlib import Path

import pytest

from hadec import i18n
from hadec.cli import summary
from hadec.models import Kill, Notice

SRC = Path(i18n.__file__).parent


@pytest.fixture(autouse=True)
def portuguese():
    i18n.set_language("pt")
    yield
    i18n.set_language("pt")


def fields(text):
    return {f for _, f, _, _ in string.Formatter().parse(text) if f}


def test_same_keys_and_parameters():
    pt, en = i18n.TEXTS["pt"], i18n.TEXTS["en"]
    assert pt.keys() == en.keys()
    for key in pt:
        assert fields(pt[key]) == fields(en[key]), key
        assert pt[key].strip() and en[key].strip(), key


def test_used_keys_exist():
    used, plurals = set(), set()
    for f in SRC.rglob("*.py"):
        if f.name == "i18n.py":
            continue
        text = f.read_text(encoding="utf-8")
        used |= set(re.findall(r'\btr\(\s*"([^"]+)"', text))
        plurals |= set(re.findall(r'\bplural\([^,()]+(?:\([^()]*\))?,\s*"([^"]+)"', text))
    wanted = used | {f"{p}.{n}" for p in plurals for n in ("one", "many")}
    assert wanted <= i18n.TEXTS["pt"].keys()


def test_every_error_code_has_text():
    codes = {"error"}
    for f in SRC.rglob("*.py"):
        text = f.read_text(encoding="utf-8")
        for call in re.findall(r"(?:MediaError|Notice)\((.*?)\)\s*(?:from|\n|\))", text, re.S):
            codes |= set(re.findall(r'(?:^|[\s(,])"([a-z0-9_]+)"', call))
    known = {"tool_missing", "unreadable", "not_video", "decode_failed", "damaged", "truncated",
             "no_folder", "disk_space", "no_permission", "bad_project",
             "project_target", "output_mismatch", "internal", "not_16_9", "wrong_video"}
    assert known <= codes
    for code in known | {"error"}:
        assert f"error.{code}" in i18n.TEXTS["pt"], code


def test_problems_have_text():
    for code in ("no_video", "no_nickname", "no_region", "no_output", "output_not_writable",
                 "bad_range"):
        assert i18n.tr(f"problem.{code}")


def test_tr():
    assert i18n.tr("problem.no_nickname") != ""
    with pytest.raises(KeyError):
        i18n.tr("nao.existe")
    with pytest.raises(ValueError):
        i18n.set_language("fr")


def test_notice():
    n = Notice("no_folder", "msg", {"folder": "C:/x"})
    assert "C:/x" in i18n.notice(n)
    i18n.set_language("en")
    assert "C:/x" in i18n.notice(n) and i18n.notice(n) != str(n)
    assert i18n.notice(Notice("desconhecido", "texto", {})) == "texto"
    assert i18n.notice(Notice("no_folder", "texto", {})) == "texto"


KILLS = [Kill(i, "F", "X", i < 12, 2, 100) for i in range(14)]


def test_summary():
    assert i18n.summary_text("ALECRIM", KILLS, 13, True) == summary("ALECRIM", KILLS, 13, True)
    i18n.set_language("en")
    assert i18n.summary_text("ALECRIM", KILLS, 13, True) == (
        "ALECRIM got 14 kills: 12 confirmed and 2 doubtful (13 clips).")
    assert i18n.summary_text("ALECRIM", KILLS[:1], 1, False) == (
        "ALECRIM got 1 kill: 1 confirmed and 0 doubtful (1 clip). Partial count.")
    assert summary("F", KILLS[:1], 1, True).startswith("F fez 1 kill")


def test_no_unused_texts():
    text = ""
    for f in SRC.rglob("*.py"):
        body = f.read_text(encoding="utf-8")
        if f.name == "i18n.py":  # sem o próprio dicionário de textos
            body = body[body.index("\n}\n", body.index("_BOTH")):]
        text += body
    quoted = set(re.findall(r"""["']([a-z_][a-z_0-9.]*)["']""", text))
    used = quoted | {f"{q}.{n}" for q in quoted for n in ("one", "many")}  # plural(n, "chave")
    unused = [k for k in i18n.TEXTS["pt"]
              if k not in used and not k.startswith(("error.", "problem."))]
    assert not unused, unused


def pkill(player, ok=True):
    return Kill(1.0, player, "PEDRA", ok, 2, 100, player)


def test_players_summary():
    kills = [pkill("MUSO")] * 4 + [pkill("ALECRIM")] * 7 + [pkill("PAPAIA")]
    assert i18n.players_summary(kills, 9, True, "pt") == (
        "ALECRIM 7 kills, MUSO 4, PAPAIA 1 (9 clipes).")
    assert i18n.players_summary(kills, 9, True, "en") == (
        "ALECRIM 7 kills, MUSO 4, PAPAIA 1 (9 clips).")


def test_players_summary_ties_and_partial():
    kills = [pkill("MUSO"), pkill("ALECRIM")]
    assert i18n.players_summary(kills, 1, False, "pt") == (
        "ALECRIM 1 kill, MUSO 1 (1 clipe). Contagem parcial.")
