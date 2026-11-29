from hadec.names import best_match, similarity


def test_names():
    assert similarity("Alecrim", " ALECRIM ") == 100
    assert similarity("ALECRIM", "ALECR1M") >= 80
    assert similarity("ALECRIM", "TOMILHO") < 60
    assert similarity("MUSO", "MLISO") >= 60
    assert similarity("", "ALECRIM") == 0
    assert similarity("", "") == 0
    assert best_match("CUMIN13", ["ALECRIM", "cumin13"]) == 100
    assert best_match("CUMIN13", []) == 0
