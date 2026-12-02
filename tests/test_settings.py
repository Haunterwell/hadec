import json
from dataclasses import replace
from pathlib import Path

import pytest

from hadec.feed import DEFAULT_IGNORED
from hadec.matches import CLOCK, CODE, MatchArea
from hadec.media import MediaError
from hadec.models import Region
from hadec.settings import (Profile, Settings, export_profiles, import_profiles, load, save,
                            settings_path)

PROFILE = Profile("Streamer", "ALECRIM", ["ALECRIM2"], 85.0, Region(0, 0.17, 0.25, 0.25), 10.0, 3.5)


def test_defaults():
    s = Settings.defaults()
    assert (s.before, s.after, s.merge, s.tolerance, s.fps) == (8.0, 4.0, True, 80.0, 2.0)
    assert (s.mode, s.subfolder, s.output) == ("clips", False, None)
    assert s.ignored == DEFAULT_IGNORED and s.profiles == [] and s.last_profile is None
    assert s.pattern == "{jogador}_{n}_{tempo}_{vitima}" and s.language in ("pt", "en")


def test_path(monkeypatch, tmp_path):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert settings_path() == tmp_path / "HADEC" / "settings.json"


def test_roundtrip(tmp_path):
    p = tmp_path / "nova" / "settings.json"
    s = replace(Settings.defaults(), output=Path("C:/Vídeos"), subfolder=True, before=0.5,
                mode="both", language="en", ignored=["X"], profiles=[PROFILE],
                last_profile="Streamer", pattern="{n}")
    save(p, s)
    assert load(p) == (s, False)
    assert [x.name for x in p.parent.iterdir()] == ["settings.json"]


def test_missing_file(tmp_path):
    assert load(tmp_path / "x.json") == (Settings.defaults(), False)


@pytest.mark.parametrize("content", ["{", "[]", '{"version": 99}', "", '"x"', "null"])
def test_bad_file_is_kept_as_copy(tmp_path, content):
    p = tmp_path / "settings.json"
    p.write_text(content, encoding="utf-8")
    assert load(p) == (Settings.defaults(), True)
    assert (tmp_path / "settings.json.bak").read_text(encoding="utf-8") == content


def test_bad_fields_fall_back_one_by_one(tmp_path):
    p = tmp_path / "settings.json"
    save(p, replace(Settings.defaults(), after=9.0))
    data = json.loads(p.read_text(encoding="utf-8"))
    data |= {"before": 90, "mode": "x", "fps": 0, "tolerance": "a", "ignored": "x",
             "pattern": "{x}", "language": "fr", "merge": "sim", "novo": 1, "profiles": [{"a": 1}],
             "output": 5, "last_profile": 7}
    p.write_text(json.dumps(data), encoding="utf-8")
    s, restored = load(p)
    assert restored is True and s == replace(Settings.defaults(), after=9.0)


def test_nan_is_rejected(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"version": 1, "before": NaN, "after": Infinity}', encoding="utf-8")
    assert load(p)[0] == Settings.defaults()


def test_seconds_snap_to_half(tmp_path):
    p = tmp_path / "settings.json"
    p.write_text('{"version": 1, "before": 7.3}', encoding="utf-8")
    assert load(p)[0].before == 7.5


def test_profiles_exchange(tmp_path):
    p = tmp_path / "perfis.json"
    export_profiles(p, [PROFILE])
    assert import_profiles(p, []) == [PROFILE]
    both = import_profiles(p, [PROFILE])
    assert [x.name for x in both] == ["Streamer", "Streamer (2)"]
    assert [x.name for x in import_profiles(p, both)] == ["Streamer", "Streamer (2)", "Streamer (3)"]


@pytest.mark.parametrize("content", ["{", "{}", '{"version": 1, "profiles": [{"name": 1}]}',
                                     '{"version": 1, "kind": "hadec-profiles", "profiles": 3}'])
def test_import_of_something_else(tmp_path, content):
    p = tmp_path / "x.json"
    p.write_text(content, encoding="utf-8")
    existing = [PROFILE]
    with pytest.raises(MediaError) as e:
        import_profiles(p, existing)
    assert e.value.code == "bad_project" and existing == [PROFILE]


OLD_IGNORED = ["BOLSA DE ALMAS", "GUARDIÃO", "ANDADOR", "A FENDA FOI CAPTURADA!", "DEVOLVEU!"]


def old_file(p, ignored):
    save(p, replace(Settings.defaults(), ignored=ignored))
    data = json.loads(p.read_text(encoding="utf-8"))
    del data["ignored_version"]
    p.write_text(json.dumps(data), encoding="utf-8")


def test_saved_settings_receive_new_objectives(tmp_path):
    p = tmp_path / "s.json"
    old_file(p, [*OLD_IGNORED, "MEU"])
    s, lost = load(p)
    assert s.ignored[:6] == [*OLD_IGNORED, "MEU"] and set(DEFAULT_IGNORED) <= set(s.ignored) and not lost


def test_objectives_the_user_removed_do_not_come_back(tmp_path):
    p = tmp_path / "s.json"
    save(p, replace(Settings.defaults(), ignored=["ANDADOR"]))
    assert load(p)[0].ignored == ["ANDADOR"]
    old_file(p, ["ANDADOR"])  # os antigos que ele apagou continuam apagados
    s = load(p)[0]
    assert "GUARDIÃO" not in s.ignored and "GUARDIÕES DA BASE" in s.ignored


def test_text_reading_device(tmp_path):
    p = tmp_path / "s.json"
    assert Settings.defaults().ocr == "cpu"
    save(p, replace(Settings.defaults(), ocr="gpu"))
    assert load(p) == (replace(Settings.defaults(), ocr="gpu"), False)
    data = json.loads(p.read_text(encoding="utf-8"))
    for value, lost in (("cuda", True), (None, True)):
        p.write_text(json.dumps(data | {"ocr": value}), encoding="utf-8")
        assert load(p)[0].ocr == "cpu" and load(p)[1] is lost
    del data["ocr"]  # configuração de antes desta opção
    p.write_text(json.dumps(data), encoding="utf-8")
    assert load(p)[0].ocr == "cpu" and not load(p)[1]


def test_settings_saved_with_the_old_decoding_choice(tmp_path):
    p = tmp_path / "s.json"
    save(p, replace(Settings.defaults(), after=9.0))
    data = json.loads(p.read_text(encoding="utf-8"))
    p.write_text(json.dumps(data | {"decode": "gpu"}), encoding="utf-8")
    assert load(p) == (replace(Settings.defaults(), after=9.0), False)
    save(p, load(p)[0])
    assert "decode" not in json.loads(p.read_text(encoding="utf-8"))


def test_old_profile_without_match_fields_loads(tmp_path):
    p = tmp_path / "settings.json"
    save(p, replace(Settings.defaults(), profiles=[PROFILE]))
    data = json.loads(p.read_text(encoding="utf-8"))
    for profile in data["profiles"]:
        del profile["split"], profile["match_area"]
    p.write_text(json.dumps(data), encoding="utf-8")
    s, lost = load(p)
    assert not lost and s.profiles[0].split is False and s.profiles[0].match_area is None


def test_profile_keeps_match_area_round_trip(tmp_path):
    p = tmp_path / "settings.json"
    with_area = replace(PROFILE, split=True, match_area=MatchArea(CODE, Region(0.8, 0.9, 0.2, 0.1)))
    s = replace(Settings.defaults(), profiles=[with_area], last=with_area, whole_match=True)
    save(p, s)
    assert load(p) == (s, False)


def test_bad_match_area_kind_is_dropped(tmp_path):
    p = tmp_path / "settings.json"
    save(p, replace(Settings.defaults(), profiles=[
        replace(PROFILE, match_area=MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1)))]))
    data = json.loads(p.read_text(encoding="utf-8"))
    data["profiles"][0]["match_area"]["kind"] = "radar"
    p.write_text(json.dumps(data), encoding="utf-8")
    s, lost = load(p)
    assert lost and s.profiles == []


def test_whole_match_is_off_by_default():
    assert Settings.defaults().whole_match is False


def test_profile_championship_roundtrip(tmp_path):
    p = tmp_path / "s.json"
    copa = replace(PROFILE, name="Copa", championship=True, players=[["ALECRIM", "A1"], ["MUSO"]])
    s = replace(Settings.defaults(), profiles=[copa])
    save(p, s)
    assert load(p)[0].profiles == [copa]


def test_old_profile_has_no_championship(tmp_path):
    p = tmp_path / "s.json"
    save(p, replace(Settings.defaults(), profiles=[PROFILE]))
    data = json.loads(p.read_text(encoding="utf-8"))
    for prof in data["profiles"]:
        prof.pop("championship", None), prof.pop("players", None)
    p.write_text(json.dumps(data), encoding="utf-8")
    got = load(p)[0].profiles[0]
    assert (got.championship, got.players) == (False, [])
