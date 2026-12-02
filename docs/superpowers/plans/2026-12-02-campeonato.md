# Modo Campeonato: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Uma chave **Campeonato** que procura kills de uma lista de jogadores numa única análise, junta kills do mesmo jogador a até 30 s e exporta uma pasta por jogador.

**Architecture:** O modo normal vira o caso de um jogador só. `Options` ganha a lista de jogadores, cada `Kill` guarda o jogador, o rastreador e o ajuste fino separam por jogador. Os cortes do Campeonato são planejados por jogador (`plan_player_cuts`) e exportados em subpastas (`export_players`), também dentro das pastas de partida. A tela ganha a chave, o campo **Jogadores**, a contagem por jogador e a coluna na revisão.

**Tech Stack:** Python 3.13, PySide6 6.12 (Qt Widgets), pytest + pytest-qt, FFmpeg em `vendor/ffmpeg`.

**Spec:** `docs/superpowers/specs/2026-12-02-campeonato-design.md`

## Global Constraints

- Intervalo do Campeonato: `CHAMPIONSHIP_GAP = 30.0` s entre kills do mesmo jogador (horário da kill); até 30 s inclusive junta.
- Kills de jogadores diferentes nunca vão para o mesmo clipe nem para a mesma kill.
- Modo normal sem mudança: mesmos cortes, nomes de arquivo e pastas de hoje.
- Perfis, configurações e análises salvos antes desta mudança continuam abrindo, no modo normal.
- Nada de nicks reais: testes, docs e imagens usam nomes inventados (ALECRIM, MUSO, PAPAIA, NUVEM…). Testes só com mídia gerada.
- Textos novos em pt e en; `tests/test_i18n.py` (chaves usadas existem e nenhuma sobra) continua passando.
- Rodar testes de interface com `QT_QPA_PLATFORM=offscreen`.

## Review Focus

1. A mesma vítima morta por dois jogadores da lista com segundos de diferença: são duas kills, uma de cada. → Task 1 (`test_same_target_two_players`).
2. Nome lido parecido com dois jogadores (ALECRIM e ALECRIN na lista): a kill vai só para o mais parecido. → Task 1 (`test_best_player_wins`).
3. Análise e perfil salvos antes do Campeonato: abrem no modo normal, e uma análise do Campeonato salva e reaberta mantém jogadores e o jogador de cada kill. → Task 2 (`test_old_files_open`, `test_championship_round_trip`).
4. Nick com caracteres proibidos em pasta (`A/B`, `CON`) ou dois nicks que dariam a mesma pasta: pasta válida, e a colisão impede analisar. → Task 2 (`test_same_folder_blocks`) e Task 3 (`test_player_folder_is_safe`).
5. Campeonato com **Separar por partida** e **Partida inteira**: um grupo nunca atravessa duas partidas, e a partida inteira sai uma vez só. → Task 3 (`test_players_inside_matches`).

---

### Task 1: Análise com vários jogadores

**Files:**
- Modify: `src/hadec/models.py`, `src/hadec/analyze.py`, `src/hadec/feed.py`, `src/hadec/tracker.py`, `src/hadec/project.py`
- Test: `tests/test_feed.py`, `tests/test_tracker.py`, `tests/test_analyze.py` (acrescentar) e `tests/test_project.py` (novo)

**Interfaces:**
- Produces:
  - `Kill.player: str = ""` (último campo). Vazio só em arquivos antigos.
  - `Options.players: list[list[str]] = field(default_factory=list)` (último campo). Vazio = modo normal. No Campeonato, `Options.names` = o primeiro nome de cada jogador.
  - `Options.groups() -> list[list[str]]`: `players` se houver, senão `[names]`.
  - `which_player(line: FeedLine, players: list[list[str]], tolerance: float, ignored: list[str]) -> tuple[int, float] | None` em `feed.py`: índice do jogador com a maior semelhança do matador (empate: o primeiro) e a nota; `None` se nenhum passa da tolerância ou o alvo é objetivo ignorado.
  - `Tracker.add(time, seen: list[tuple[str, str, float, str]])` — o 4º valor é o jogador; uma linha só continua o rastro do mesmo jogador. `Tracker.kills()` preenche `Kill.player`.
  - `analyze(...)` atribui cada kill ao primeiro nome do grupo; no modo normal, `player = names[0]`.
  - `project.parse`/`parse_kill` aceitam `players` e `player` ausentes.

- [ ] **Step 1: Write the failing tests**

```python
def test_best_player_wins():
    line = FeedLine("ALECRIN", "MUSO", 0)
    assert which_player(line, [["ALECRIM"], ["ALECRIN"]], 80, [])[0] == 1
    assert which_player(FeedLine("ZZZ", "MUSO", 0), [["ALECRIM"]], 80, []) is None

def test_tie_goes_to_first():
    assert which_player(FeedLine("PAPAIA", "X", 0), [["PAPAIA"], ["PAPAIA2", "PAPAIA"]], 80, [])[0] == 0

def test_same_target_two_players():
    t = Tracker()
    t.add(10, [("ALECRIM", "NUVEM", 99, "ALECRIM"), ("MUSO", "NUVEM", 99, "MUSO")])
    t.add(10.5, [("ALECRIM", "NUVEM", 99, "ALECRIM"), ("MUSO", "NUVEM", 99, "MUSO")])
    assert sorted(k.player for k in t.kills()) == ["ALECRIM", "MUSO"]

def test_analyze_championship(fake_source):   # reaproveita a fonte falsa de test_analyze
    # quadros com "ALECRIM ✕ NUVEM" (t=5) e "MUSO ✕ PEDRA" (t=9) e "PAPAIA ✕ X" (fora da lista)
    result = analyze(info, Options(["ALECRIM", "MUSO"], AREA, 0, 20, 2, 80, [],
                                   players=[["ALECRIM", "ALECR1M"], ["MUSO"]]), ...)
    assert [(k.player, k.target) for k in result.kills] == [("ALECRIM", "NUVEM"), ("MUSO", "PEDRA")]

def test_normal_mode_sets_player():
    # mesma análise sem players: toda kill tem player == names[0]

def test_old_project_loads():
    # dict de projeto sem "players" e kill sem "player" → Options.players == [], Kill.player == ""
```

- [ ] **Step 2: Run** `pytest tests/test_feed.py tests/test_tracker.py tests/test_analyze.py tests/test_project.py -q` → FAIL (`which_player` e `player` não existem)
- [ ] **Step 3: Implement** — `_player_lines` usa `which_player` sobre `options.groups()` e devolve o jogador; `_refine` só aceita linhas do mesmo `kill.player`; `classify` e `player_kill` continuam como estão.
- [ ] **Step 4: Run** o mesmo comando → PASS, e `pytest -q` inteiro → PASS (modo normal intacto)
- [ ] **Step 5: Commit** — `feat: analysis that tells players apart`

---

### Task 2: Cortes por jogador e estado da sessão

**Files:**
- Modify: `src/hadec/cuts.py`, `src/hadec/settings.py`, `src/hadec/session.py`, `src/hadec/export.py` (só `MatchJob`), `src/hadec/i18n.py`
- Test: `tests/test_cuts.py`, `tests/test_settings.py`, `tests/test_session.py`

**Interfaces:**
- Consumes: `Kill.player`, `Options.players` (Task 1).
- Produces:
  - `CHAMPIONSHIP_GAP = 30.0` e `plan_player_cuts(items: list[tuple[Kill, float, float]], duration: float, gap: float = CHAMPIONSHIP_GAP) -> dict[str, list[Cut]]` em `cuts.py`: por jogador, na ordem da primeira kill; kills ordenadas por tempo; uma kill entra no grupo anterior do mesmo jogador se `kill.time - last.time <= gap` **ou** se o clipe dela começa antes do fim do grupo; o clipe vai de `max(0, primeira.time - before)` a `min(duration, última.time + after)` usando o before da primeira e o after da última (o maior fim vale se um after anterior for maior).
  - `player_folder(player: str) -> str` em `cuts.py`: `safe_name(player)` ou `"jogador"`.
  - `Profile.championship: bool = False`, `Profile.players: list[list[str]] = field(default_factory=list)` (últimos campos); `settings._profile` lê com `.get`.
  - `parse_players(text: str) -> list[list[str]]` e `players_text(players: list[list[str]]) -> str` em `session.py` (uma linha por jogador, outros nomes depois de vírgula, linhas e nomes vazios ignorados, espaços aparados).
  - `Session.championship: bool`, `Session.players: list[list[str]]`; `apply_profile`/`to_profile` incluem os dois.
  - `Session.problems()`: com Campeonato, troca `no_nickname` por `no_players` (lista vazia) e `duplicate_player` (nome repetido ignorando maiúsculas e acentos, ou dois jogadores com o mesmo `player_folder`).
  - `Session.options()`: com Campeonato, `names = [p[0] for p in players]`, `players = players`.
  - `Session.by_player() -> bool`: `bool(self.analyzed and self.analyzed.players)` — depois da análise vale o salvo.
  - `Session.player_cuts(items: list[Item]) -> dict[str, list[Cut]]`; `clip_count` soma os cortes por jogador quando `by_player()`.
  - `MatchJob.players: dict[str, list[Cut]] | None = None` (último campo); `match_jobs` preenche com `player_cuts` dos itens da partida quando `by_player()`.
  - `Session.add_manual(time: float, player: str | None = None) -> Item` — sem `player`, `self.player`.
  - Textos: `problem.no_players` ("Coloque pelo menos um jogador" / "Add at least one player"), `problem.duplicate_player` ("Há jogadores repetidos na lista" / "The list has repeated players").

- [ ] **Step 1: Write the failing tests**

```python
def test_gap_30_joins_31_splits():
    k = lambda t, p="ALECRIM": Kill(t, p, "X", True, 3, 99, player=p)
    got = plan_player_cuts([(k(10), 8, 4), (k(40), 8, 4), (k(71.5), 8, 4)], 600)
    assert [(c.start, c.end, len(c.kills)) for c in got["ALECRIM"]] == [(2, 44, 2), (63.5, 75.5, 1)]

def test_chain_of_three():
    # 10, 35, 60 → um corte só (cada uma a até 30 s da anterior)

def test_players_never_join():
    got = plan_player_cuts([(k(10), 8, 4), (k(11, "MUSO"), 8, 4)], 600)
    assert list(got) == ["ALECRIM", "MUSO"] and all(len(v) == 1 for v in got.values())

def test_overlap_joins_same_player():
    # before=60/after=60 com kills a 45 s → um corte

def test_parse_players():
    assert parse_players(" ALECRIM, ALECR1M \n\nMUSO,\n") == [["ALECRIM", "ALECR1M"], ["MUSO"]]
    assert parse_players(players_text([["A", "B"], ["C"]])) == [["A", "B"], ["C"]]

def test_championship_problems(session):
    session.championship = True
    assert "no_players" in session.problems() and "no_nickname" not in session.problems()
    session.players = [["ALECRIM"], ["alecrím"]]
    assert "duplicate_player" in session.problems()

def test_same_folder_blocks(session):
    session.championship, session.players = True, [["A/B"], ["A_B"]]   # mesmo player_folder
    assert "duplicate_player" in session.problems()

def test_old_files_open(tmp_path):
    # settings.json com perfil sem championship/players → Profile.championship False, players []
    # análise salva sem players/player → Session.by_player() False

def test_championship_round_trip(session):
    # set_result com kills de dois jogadores e options.players; save; open → players e Kill.player iguais

def test_match_jobs_by_player(session):
    # duas partidas, kills de ALECRIM nas duas a 20 s da fronteira → job de cada partida tem seu corte; nenhum atravessa

def test_add_manual_player(session):
    assert session.add_manual(5, "MUSO").kill.player == "MUSO"
```

- [ ] **Step 2: Run** `pytest tests/test_cuts.py tests/test_settings.py tests/test_session.py -q` → FAIL
- [ ] **Step 3: Implement** conforme as interfaces.
- [ ] **Step 4: Run** o mesmo comando e `pytest -q` → PASS
- [ ] **Step 5: Commit** — `feat: championship cuts and session state`

---

### Task 3: Exportar por jogador, na janela e na linha de comando

**Files:**
- Modify: `src/hadec/export.py`, `src/hadec/gui/result_dialog.py` (`ExportDialog.start`), `src/hadec/cli.py`
- Test: `tests/test_export.py`, `tests/gui/test_result.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `plan_player_cuts`, `player_folder`, `MatchJob.players`, `Session.by_player`, `Session.player_cuts` (Task 2).
- Produces:
  - `export_players(info: VideoInfo, by_player: dict[str, list[Cut]], folder: Path, clips: bool, joined: bool, progress, cancelled, pattern: str = DEFAULT_PATTERN) -> ExportReport` em `export.py`: para cada jogador com cortes, `folder / player_folder(player)` (cria se não existe; reaproveita se existe — os arquivos já não sobrescrevem), chama `export(...)` com o nome do jogador; progresso dividido igualmente entre jogadores; espaço em disco conferido uma vez para o total.
  - `export_matches`: quando `job.players` não é `None`, exporta a parte de clipes/vídeo único com `export_players` dentro da pasta da partida; a partida inteira continua uma por partida.
  - `ExportDialog.start`: com `session.by_player()`, usa `export_players` (ou `export_matches` com jobs por jogador); parâmetro novo `export_players: Callable = export_players` para os testes.
  - CLI `analyze`: `--jogador "NOME,OUTRO"` repetível; `--name` deixa de ser obrigatório; exatamente um dos dois (erro do argparse se nenhum ou ambos). CLI `export`: se a análise tem `players`, exporta por jogador.

- [ ] **Step 1: Write the failing tests**

```python
def test_export_players(sample_video, tmp_path):
    info = probe(sample_video())
    report = export_players(info, {"ALECRIM": [Cut(2, 6, (kill(4, "ALECRIM"),))],
                                   "MUSO": [Cut(10, 14, (kill(12, "MUSO"),))]},
                            tmp_path, True, False, lambda p: None, lambda: False)
    assert sorted(p.relative_to(tmp_path).parts[0] for p in report.files) == ["ALECRIM", "MUSO"]
    assert (tmp_path / "ALECRIM").is_dir() and report.files[0].name.startswith("ALECRIM_01_")

def test_joined_per_player(sample_video, tmp_path):
    # joined=True, clips=False → ALECRIM/ALECRIM_todas.mp4 e MUSO/MUSO_todas.mp4

def test_player_folder_is_safe(sample_video, tmp_path):
    # jogador "CON" e "A/B" → pastas válidas dentro de tmp_path

def test_players_inside_matches(sample_video, tmp_path):
    # export_matches com dois MatchJob com players e whole=True →
    # "Partida 1 - …/ALECRIM/…", "Partida 2 - …/ALECRIM/…" e um "Partida N - completa.mp4" por partida

def test_export_dialog_uses_players(qtbot, session_by_player):
    # ExportDialog com export_players falso → chamado com {"ALECRIM": [...], "MUSO": [...]}

def test_cli_jogador(tmp_path, ...):
    # analyze --jogador "ALECRIM,ALECR1M" --jogador MUSO → análise salva com players; --name junto → exit 2
```

- [ ] **Step 2: Run** `pytest tests/test_export.py tests/gui/test_result.py tests/test_cli.py -q` → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** o mesmo comando e `pytest -q` → PASS
- [ ] **Step 5: Commit** — `feat: export a folder per player`

---

### Task 4: Chave Campeonato e lista de jogadores na tela principal

**Files:**
- Modify: `src/hadec/gui/main_window.py`, `src/hadec/gui/preview.py`, `src/hadec/feed.py` (nada novo, só uso), `src/hadec/i18n.py`
- Test: `tests/gui/test_main_window.py`, `tests/gui/test_preview.py`

**Interfaces:**
- Consumes: `Session.championship/players`, `parse_players`, `players_text` (Task 2); `which_player` (Task 1).
- Produces:
  - `MainWindow.championship` (`Switch`, no card Cortes, depois de **Separar por partida**/**Partida inteira**: ordem merge, split, whole, championship) e `MainWindow.players` (`QPlainTextEdit` no card Jogador, com placeholder `main.players_hint`, altura de umas 5 linhas).
  - Com a chave ligada: `nickname`, `aliases` e seus rótulos escondidos; `players` e seu rótulo visíveis; `merge` desmarcado e desabilitado sem mudar `settings.merge` (ao desligar, volta a mostrar `settings.merge`).
  - `_changed` grava `session.championship` e `session.players = parse_players(self.players.toPlainText())`; `load` preenche com `players_text`.
  - `PreviewPanel.set_reading(names, tolerance, ignored, players: list[list[str]] | None = None)`; com `players`, **Testar** classifica por `which_player` e mostra `region.kill_of` / `region.death_of` com o nome do jogador.
  - Textos: `main.championship` ("Campeonato" / "Championship"), `main.players` ("Jogadores" / "Players"), `main.players_hint` ("Um jogador por linha; outros nomes depois de vírgula" / "One player per line; other names after a comma"), `region.kill_of` ("kill de {player}" / "kill by {player}"), `region.death_of` ("morte de {player}" / "death of {player}").

- [ ] **Step 1: Write the failing tests**

```python
def test_championship_swaps_fields(make, sample_video):
    w = make(ready=sample_video())
    w.championship.setChecked(True)
    assert w.players.isVisible() and not w.nickname.isVisible()
    assert not w.merge.isEnabled() and not w.merge.isChecked() and w.session.settings.merge
    assert tr("problem.no_players") in w.problems.text()
    w.players.setPlainText("ALECRIM, ALECR1M\nMUSO")
    assert w.session.players == [["ALECRIM", "ALECR1M"], ["MUSO"]] and w.analyze_button.isEnabled()
    w.championship.setChecked(False)
    assert w.merge.isEnabled() and w.merge.isChecked()

def test_championship_is_saved_in_profile(make, sample_video):
    # liga, preenche, save_profile → Profile.championship True e players iguais; reabrir a janela mantém

def test_preview_test_names_player(qtbot, sample_video):
    p = loaded(qtbot, sample_video, FakeReader())
    p.set_reading(["ALECRIM", "MUSO"], 80, [], players=[["ALECRIM"], ["MUSO"]])
    p.test_button.click()
    # linhas "ALECRIM → MUSO: kill de ALECRIM" e "MUSO → ALECRIM: kill de MUSO"

def test_window_fits_small_screen_with_players(make, sample_video):   # pt e en
    # championship ligado: minimumSizeHint ≤ 1366×728
```

- [ ] **Step 2: Run** `pytest tests/gui/test_main_window.py tests/gui/test_preview.py -q` → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** o mesmo comando e `pytest -q` → PASS
- [ ] **Step 5: Commit** — `feat: championship switch and player list`

---

### Task 5: Resultado por jogador e revisão

**Files:**
- Modify: `src/hadec/i18n.py` (`players_summary`), `src/hadec/gui/result_dialog.py`, `src/hadec/gui/main_window.py` (rótulo do resultado), `src/hadec/gui/review.py`
- Test: `tests/test_i18n.py`, `tests/gui/test_result.py`, `tests/gui/test_review.py`

**Interfaces:**
- Consumes: `Session.by_player`, `Session.player_cuts`, `Session.add_manual(time, player)` (Task 2).
- Produces:
  - `players_summary(kills: list[Kill], clips: int, completed: bool, language: str | None = None) -> str` em `i18n.py`: "ALECRIM 7 kills, MUSO 4, PAPAIA 1 ({clips})." — jogadores na ordem de mais kills (empate: ordem alfabética); o primeiro leva a palavra "kills" com plural; parcial acrescenta `summary.partial`. Textos `summary.players` ("{list} ({clips})." / igual em en).
  - `ResultDialog` e `MainWindow.result_label` usam `players_summary` quando `session.by_player()`.
  - Revisão: com `by_player()`, coluna **Jogador** (`review.player`, "Jogador" / "Player") logo depois de **Horário**; **Adicionar kill aqui** chama `ReviewWindow.ask_player(names: list[str]) -> str | None` (padrão: `QInputDialog.getItem`, trocado nos testes); cancelar não adiciona nada. Texto `review.which_player` ("De qual jogador é a kill?" / "Whose kill is it?").

- [ ] **Step 1: Write the failing tests**

```python
def test_players_summary():
    kills = [kill("MUSO")] * 4 + [kill("ALECRIM")] * 7 + [kill("PAPAIA")]
    assert players_summary(kills, 9, True, "pt") == "ALECRIM 7 kills, MUSO 4, PAPAIA 1 (9 clipes)."

def test_result_dialog_counts_players(qtbot, session_by_player): ...
def test_review_player_column(qtbot, session_by_player): ...    # cabeçalho "Jogador" e célula "MUSO"
def test_review_add_asks_player(qtbot, session_by_player):
    # ask_player → "MUSO": nova linha com MUSO; ask_player → None: nada muda
def test_review_normal_has_no_player_column(qtbot, session): ...
```

- [ ] **Step 2: Run** `pytest tests/test_i18n.py tests/gui/test_result.py tests/gui/test_review.py -q` → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** o mesmo comando e `pytest -q` → PASS
- [ ] **Step 5: Commit** — `feat: per-player result and review`

---

### Task 6: Tutorial, imagens e conferência no app

**Files:**
- Modify: `docs/TUTORIAL.md`, `docs/TUTORIAL.en.md`, `README.md`, `README.en.md` (uma linha nos recursos), `docs/img/7-campeonato-pt.png`, `docs/img/7-championship-en.png` (novas)
- Script de imagens: na pasta temporária da sessão (fora do Git), a partir do `tut2.py` atual, com dois jogadores inventados no vídeo sintético.

- [ ] **Step 1:** Gerar a tela principal com o Campeonato ligado (lista ALECRIM, MUSO) e a pergunta do fim com a contagem por jogador, em pt e en. Olhar cada imagem: nada cortado.
- [ ] **Step 2:** Seção nova "Campeonato (opcional)" no tutorial, nos dois idiomas, depois de "Separar por partida": para que serve (melhores momentos), lista um por linha com outros nomes depois de vírgula, regra dos 30 s, uma pasta por jogador (com o exemplo de pastas), lista salva no perfil, analisar de novo se faltou alguém.
- [ ] **Step 3:** Varredura: nenhum nick real, caminho do usuário ou quadro de VOD real nos arquivos novos.
- [ ] **Step 4:** Abrir o app de verdade em 1366×768, capturando só a janela (`w.grab()`), e conferir.
- [ ] **Step 5:** `pytest -q` → todos passam.
- [ ] **Step 6: Commit** — `docs: championship mode in the tutorial`
