# Separar por partida: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Separar os clipes exportados em uma subpasta por partida, lendo o relógio (ou o código da partida) nos momentos das kills, e permitir cortar a partida inteira.

**Architecture:** Um módulo novo, `src/hadec/matches.py`, faz o trabalho puro: interpreta o texto lido (relógio ou código), agrupa as kills por partida e acha o início e o fim de cada uma usando uma função `look(tempo) -> marca`. Na exportação, `look` tira um quadro do vídeo, recorta a área e passa pelo OCR. `export.py` ganha a exportação por partida, que reaproveita `export()` por pasta. Perfil, sessão, CLI e tela só passam a área adiante.

**Tech Stack:** Python 3.13, RapidOCR (via `hadec.ocr.Reader`), FFmpeg vendorizado, PySide6, pytest (`QT_QPA_PLATFORM=offscreen` nos testes de tela).

**Spec:** `docs/superpowers/specs/2026-12-02-separar-por-partida-design.md`

## Global Constraints

- Opção desligada por padrão; perfis, configurações e análises antigos abrem sem erro e com ela desligada.
- Nome da pasta: `Partida N - DD-MM-AAAA` (pt) e `Match N - YYYY-MM-DD` (en), data local do dia da exportação.
- Partida inteira: `Partida N - completa.mp4` (pt) / `Match N - full.mp4` (en), dentro da pasta da partida.
- Kills na mesma partida quando o início estimado (`tempo da kill − relógio`) varia no máximo **300 s**.
- Borda só vale com **2 leituras seguidas** sem a partida; passo de **30 s**, depois busca binária até **1 s**.
- Código da partida: sequência de pelo menos **6 dígitos**; mesma partida se igual ou com **no máximo 1 algarismo diferente** (mesmo tamanho).
- Leitura falhou na kill: tenta de novo em **+1 s** e **−1 s**.
- Nada de vídeo real, print de streamer ou nick real em testes, docs ou commits; vídeos de teste são gerados.
- O vídeo original nunca é alterado; arquivos e pastas existentes nunca são substituídos (`free_path`).
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Rodar a suíte: `.venv/Scripts/python -m pytest -q` (com `QT_QPA_PLATFORM=offscreen`).

## Review Focus

1. OCR do relógio sem os dois-pontos (`1517`, `15 17`) ou com ponto (`15.17`): deve virar 15:17, não "sem relógio". → Task 1.
2. Partida com mais de 1 hora (`1:02:03`): deve virar 3723 s. → Task 1.
3. Duas partidas seguidas com lobby curto: a busca de bordas de uma não pode invadir a outra. → Task 2.
4. Kill em que o relógio não aparece (tela de morte, mapa aberto): a kill não some, entra na partida que contém o instante. → Task 2.
5. Pasta `Partida 1 - 02-12-2026` já existente de uma exportação anterior no mesmo dia: cria `(2)`, sem misturar arquivos. → Task 3.

---

### Task 1: Ler a marca da partida no texto

**Files:**
- Create: `src/hadec/matches.py`
- Test: `tests/test_matches.py`

**Interfaces:**
- Consumes: `hadec.models.TextBox`, `hadec.models.Region`.
- Produces:
  - `CLOCK = "clock"`, `CODE = "code"`
  - `@dataclass(frozen=True) class MatchArea: kind: str; region: Region`
  - `Mark = int | str` (segundos do relógio ou código)
  - `parse_clock(text: str) -> int | None`
  - `parse_code(text: str) -> str | None`
  - `same_code(a: str, b: str) -> bool`
  - `read_mark(boxes: list[TextBox], kind: str) -> Mark | None` (junta os textos da área, da esquerda para a direita, e aplica o parser do tipo)

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("text, seconds", [
    ("15:17", 917), ("2:12", 132), ("0:00", 0), ("1:02:03", 3723),
    ("15.17", 917), ("1517", 917), ("15 17", 917), ("I5:l7", 917), ("O2:12", 132)])
def test_parse_clock(text, seconds):
    assert parse_clock(text) == seconds

@pytest.mark.parametrize("text", ["", "ALMAS", "15:77", "99999", "12"])
def test_parse_clock_rejects(text):
    assert parse_clock(text) is None

def test_parse_code_takes_longest_digits():
    assert parse_code("PARTIDA: 1977254 v3") == "1977254"
    assert parse_code("ID 12345") is None

def test_same_code_allows_one_wrong_digit():
    assert same_code("1977254", "1977254")
    assert same_code("1977254", "1977284")
    assert not same_code("1977254", "1971284")
    assert not same_code("1977254", "19772540")

def test_read_mark_joins_boxes_left_to_right():
    boxes = [TextBox("17", 0.6, 0, 0.3, 1, 0.9), TextBox("15:", 0.1, 0, 0.4, 1, 0.9)]
    assert read_mark(boxes, CLOCK) == 917
    assert read_mark([], CLOCK) is None
```
- [ ] **Step 2: Run to verify they fail**

Run: `.venv/Scripts/python -m pytest tests/test_matches.py -q`
Expected: FAIL, `ModuleNotFoundError: hadec.matches`

- [ ] **Step 3: Implement the five names above in `src/hadec/matches.py`**

Relógio: troca `O/o→0`, `I/l/|→1`, `.`/`;`/espaço entre dígitos `→:`; aceita `H:MM:SS`, `M:SS`, `MM:SS`; só dígitos com 3 ou 4 caracteres viram `M:SS`/`MM:SS`; segundos e minutos (quando há horas) precisam ser < 60.

- [ ] **Step 4: Run to verify they pass**

Run: `.venv/Scripts/python -m pytest tests/test_matches.py -q` → PASS

- [ ] **Step 5: Commit** — `feat: read match clock and code`

---

### Task 2: Agrupar kills e achar as bordas

**Files:**
- Modify: `src/hadec/matches.py`
- Test: `tests/test_matches.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `@dataclass(frozen=True) class Match: number: int; start: float; end: float; members: tuple[int, ...]` — `members` são índices na lista de tempos recebida.
  - `find_matches(times: list[float], look: Callable[[float], Mark | None], kind: str, duration: float, cancelled: Callable[[], bool] = lambda: False) -> list[Match]` — devolve `[]` se `cancelled()` ficar verdadeiro; quem chama confere `cancelled()` para distinguir de "nenhuma partida".

Algoritmo (o que os testes não determinam sozinhos):

```
1. marca de cada kill: look(t); se None, look(t+1); se None, look(t-1)   (limitado a [0, duration])
2. relógio: início estimado = t_lido − marca. Em ordem de tempo, nova partida quando
   |estimado − estimado da partida atual| > 300. Código: nova partida quando not same_code.
   Kills sem marca ficam de fora por enquanto. Nenhuma kill com marca → return [].
3. "mesma partida em x": relógio → look(x) é int e |(x − look(x)) − estimado do grupo| ≤ 300;
   código → look(x) é str e same_code(look(x), código do grupo).
4. bordas, grupo a grupo em ordem: limite esquerdo = fim da partida anterior (ou 0);
   limite direito = primeira kill com marca do próximo grupo (ou duration).
   Partindo da primeira (última) kill marcada, anda 30 s em direção ao limite enquanto "mesma";
   ao achar x fora, confirma com x∓1 s também fora (2 leituras seguidas); se a confirmação
   for "mesma", continua andando a partir dali. Busca binária entre o último "mesma" e o
   x confirmado até a distância ser ≤ 1 s; a borda é o último ponto "mesma".
   Relógio: o primeiro passo para trás pode saltar direto para o início estimado.
5. kills sem marca: vão para a partida cujo [start, end] contém o tempo; senão, a anterior
   mais próxima; senão, a seguinte.
6. numerar a partir de 1 em ordem de start; members em ordem crescente.
```

- [ ] **Step 1: Write the failing tests** (todas com um `look` falso construído a partir de uma lista de partidas `(início, fim, código)`, sem vídeo)

```python
def fake_clock(*games, pause=None, holes=()):
    """games: (início, fim) na VOD. pause=(instante, duração) congela o relógio. holes: instantes sem leitura."""
    ...

def test_two_games_two_matches():
    look = fake_clock((100, 1900), (2200, 4000))
    m = find_matches([500, 900, 2500, 3900], look, CLOCK, 5000)
    assert [x.members for x in m] == [(0, 1), (2, 3)]
    assert [x.number for x in m] == [1, 2]
    assert abs(m[0].start - 100) <= 1 and abs(m[0].end - 1900) <= 1
    assert abs(m[1].start - 2200) <= 1 and abs(m[1].end - 4000) <= 1

def test_pause_keeps_one_match():
    look = fake_clock((100, 2500), pause=(1000, 240))
    assert len(find_matches([500, 2000], look, CLOCK, 3000)) == 1

def test_kill_without_clock_goes_to_containing_match():
    look = fake_clock((100, 1900), (2200, 4000), holes=[2499, 2500, 2501])
    m = find_matches([500, 2500, 3000], look, CLOCK, 5000)
    assert m[1].members == (1, 2)

def test_single_bad_read_does_not_end_match():
    look = fake_clock((100, 1900), holes=[1000])
    m = find_matches([500, 1500], look, CLOCK, 3000)
    assert abs(m[0].end - 1900) <= 1

def test_short_lobby_bounds_do_not_overlap():
    look = fake_clock((0, 1800), (1830, 3600))
    m = find_matches([1700, 1900], look, CLOCK, 3600)
    assert m[0].end <= m[1].start

def test_no_clock_anywhere_returns_empty():
    assert find_matches([10, 20], lambda t: None, CLOCK, 100) == []

def test_code_groups_by_code_with_one_wrong_digit():
    look = fake_code((0, 1000, "1977254"), (1200, 2000, "1980001"), typo_at=500)
    m = find_matches([300, 500, 1500], look, CODE, 2500)
    assert [x.members for x in m] == [(0, 1), (2,)]

def test_cancel_returns_empty():
    look = fake_clock((100, 1900))
    assert find_matches([500], look, CLOCK, 3000, cancelled=lambda: True) == []
```

`fake_code` é análogo a `fake_clock`, devolvendo o código dentro de cada partida, `None` fora, e um código com 1 algarismo trocado no instante `typo_at`.

- [ ] **Step 2: Run to verify they fail** — `pytest tests/test_matches.py -q` → FAIL (`find_matches` não existe)
- [ ] **Step 3: Implement `Match` and `find_matches`** seguindo o algoritmo acima.
- [ ] **Step 4: Run to verify they pass** → PASS
- [ ] **Step 5: Commit** — `feat: group kills by match and find match bounds`

---

### Task 3: Ler o vídeo e exportar por partida

**Files:**
- Modify: `src/hadec/matches.py` (adiciona `video_look`)
- Modify: `src/hadec/export.py`
- Modify: `src/hadec/cuts.py` (adiciona `match_folder`, `whole_name`, `free_dir`)
- Test: `tests/test_matches.py`, `tests/test_export.py`, `tests/test_cuts.py`

**Interfaces:**
- Consumes: Tasks 1–2; `frames.grab_frame`, `frames.cut_out`; `export.export`, `export._copy`, `export._check`, `export.real_start`.
- Produces:
  - `video_look(info: VideoInfo, area: MatchArea, reader) -> Callable[[float], Mark | None]` — `grab_frame` + `cut_out` + `reader.read` + `read_mark`; `MediaError` na leitura de um quadro vira `None`.
  - `match_folder(number: int, day: date, language: str) -> str` → `"Partida 1 - 02-12-2026"` / `"Match 1 - 2026-12-02"`
  - `whole_name(number: int, language: str) -> str` → `"Partida 1 - completa.mp4"` / `"Match 1 - full.mp4"`
  - `free_dir(path: Path) -> Path` — como `free_path`, para pastas: `"… (2)"`.
  - `@dataclass(frozen=True) class MatchJob: match: Match; cuts: list[Cut]`
  - `export_matches(info, jobs: list[MatchJob], player, folder, clips: bool, joined: bool, whole: bool, margin: tuple[float, float], progress, cancelled, pattern=DEFAULT_PATTERN, day: date | None = None, language: str = "pt") -> ExportReport` — `day` padrão `date.today()`. Para cada job, cria `free_dir(folder / match_folder(...))`, chama `export()` com uma fração do progresso e, se `whole`, copia `[max(0, start − margin[0]), min(duration, end + margin[1])]` para `whole_name` com `_copy` + `_check`. Arquivos e falhas de cada pasta vão para o mesmo `ExportReport`. A conferência de espaço em disco soma a duração das partidas inteiras.

- [ ] **Step 1: Write the failing tests**

```python
# test_cuts.py
def test_match_folder_names():
    assert match_folder(1, date(2026, 12, 2), "pt") == "Partida 1 - 02-12-2026"
    assert match_folder(3, date(2026, 12, 2), "en") == "Match 3 - 2026-12-02"
    assert whole_name(2, "pt") == "Partida 2 - completa.mp4"

def test_free_dir(tmp_path):
    (tmp_path / "Partida 1 - 02-12-2026").mkdir()
    assert free_dir(tmp_path / "Partida 1 - 02-12-2026").name == "Partida 1 - 02-12-2026 (2)"

# test_matches.py
def test_video_look_reads_the_marked_area(sample_video):
    info = probe(sample_video())
    seen = []
    class Reader:
        def read(self, image):
            seen.append(image.shape)
            return [TextBox("15:17", 0, 0, 1, 1, 0.9)]
    look = video_look(info, MatchArea(CLOCK, Region(0.4, 0, 0.2, 0.1)), Reader())
    assert look(5.0) == 917
    assert seen == [(72, 256, 3)]

# test_export.py  (vídeo gerado de 30 s, quadro-chave a cada 2 s)
def test_export_matches_makes_one_folder_per_match(sample_video, tmp_path):
    info = probe(sample_video())
    k = lambda t: Kill(t, "ALECRIM", "MUSO", True, 3, 100.0)
    jobs = [MatchJob(Match(1, 2, 12, (0,)), [Cut(4, 8, (k(6),))]),
            MatchJob(Match(2, 16, 28, (1, 2)), [Cut(18, 22, (k(20),)), Cut(24, 27, (k(25),))])]
    out = tmp_path / "out"; out.mkdir()
    r = export_matches(info, jobs, "ALECRIM", out, True, True, True, (1, 1), lambda p: None,
                       lambda: False, day=date(2026, 12, 2))
    assert not r.failures
    one, two = out / "Partida 1 - 02-12-2026", out / "Partida 2 - 02-12-2026"
    assert sorted(p.name for p in one.iterdir()) == [
        "ALECRIM_01_00h00m06s_MUSO.mp4", "ALECRIM_todas.mp4", "Partida 1 - completa.mp4"]
    assert sorted(p.name for p in two.iterdir())[0].startswith("ALECRIM_01_")
    assert 12 <= probe(one / "Partida 1 - completa.mp4").duration <= 13.2

def test_export_matches_never_reuses_an_existing_folder(sample_video, tmp_path):
    ...  # cria "Partida 1 - 02-12-2026" com um arquivo, exporta, confere "(2)" e o arquivo antigo intacto
```

- [ ] **Step 2: Run to verify they fail** → FAIL (nomes não existem)
- [ ] **Step 3: Implement the names above**
- [ ] **Step 4: Run to verify they pass** → PASS, e `pytest tests/test_export.py -q` inteiro continua passando
- [ ] **Step 5: Commit** — `feat: export clips into one folder per match`

---

### Task 4: Perfil, configurações e sessão

**Files:**
- Modify: `src/hadec/settings.py`, `src/hadec/session.py`, `src/hadec/checks.py` (se precisar de um leitor para `MatchArea`)
- Test: `tests/test_settings.py`, `tests/test_session.py`

**Interfaces:**
- Consumes: `MatchArea`, `find_matches`, `video_look`, `MatchJob` (Tasks 1–3).
- Produces:
  - `Profile` ganha, no fim e com padrão, `split: bool = False` e `match_area: MatchArea | None = None`. Leitura com `v.get(...)`: perfis antigos continuam válidos.
  - `Settings` ganha `whole_match: bool = False` (leitor `boolean`).
  - `Session` ganha `split: bool`, `match_area: MatchArea | None`; `apply_profile`/`to_profile` e o arquivo de análise (`_fields`) levam os dois.
  - `Session.problems()` devolve `"no_match_area"` quando `split` está ligado e `match_area` é `None`.
  - `Session.match_jobs(items: list[Item], look, cancelled) -> list[MatchJob]` — chama `find_matches` com os tempos das kills, planeja os cortes **por partida** com `plan_cuts` (assim "juntar kills próximas" nunca cruza partidas) e devolve `[]` se não achou partidas.

- [ ] **Step 1: Write the failing tests**

```python
def test_old_profile_without_match_fields_loads(tmp_path):   # settings.json de antes, sem split/match_area
    s, lost = load(old_settings_file(tmp_path))
    assert not lost and s.profiles[0].split is False and s.profiles[0].match_area is None

def test_profile_keeps_match_area_round_trip(tmp_path): ...  # save → load preserva MatchArea(CODE, Region(...))

def test_whole_match_setting_round_trip(tmp_path): ...

def test_split_without_area_is_a_problem(session_ready):
    session_ready.split = True
    assert "no_match_area" in session_ready.problems()

def test_match_jobs_never_merge_across_matches(session_with_items):
    # kills a 1795 s e 1805 s, partidas (0, 1800) e (1801, 3600), merge ligado
    jobs = session_with_items.match_jobs(session_with_items.items, look, lambda: False)
    assert [len(j.cuts) for j in jobs] == [1, 1]

def test_saved_analysis_keeps_split_and_area(tmp_path): ...  # save() → Session.open()
```

- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** `pytest tests/test_settings.py tests/test_session.py -q` → PASS
- [ ] **Step 5: Commit** — `feat: keep the match area in profiles and sessions`

---

### Task 5: Linha de comando

**Files:**
- Modify: `src/hadec/cli.py`
- Test: `tests/test_cli.py`

**Interfaces:**
- Consumes: Tasks 1–4.
- Produces: no subcomando `export`, `--partidas {relogio,codigo}`, `--area-partida x,y,w,h` (mesmo formato de `--region`) e `--partida-inteira`. `--partidas` sem `--area-partida` é erro de argumento. Com `--partidas`, usa `Reader()` + `video_look` + `find_matches` e `export_matches`; se nenhuma partida for achada, avisa em stderr ("Não achei o relógio; os clipes ficaram direto na pasta.") e exporta como hoje.

- [ ] **Step 1: Write the failing tests** — argumentos aceitos/recusados; com `look` trocado por um falso (monkeypatch de `hadec.cli.video_look`), `export` cria as pastas `Partida N - <hoje>`; sem partidas, aviso no stderr e clipes na raiz.
- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** `pytest tests/test_cli.py -q` → PASS
- [ ] **Step 5: Commit** — `feat: split by match from the command line`

---

### Task 6: Janela de marcar a área do relógio

**Files:**
- Modify: `src/hadec/gui/region_dialog.py`, `src/hadec/i18n.py`
- Test: `tests/gui/test_region.py`

**Interfaces:**
- Consumes: `MatchArea`, `CLOCK`, `CODE`, `read_mark`.
- Produces: `RegionDialog(..., match: MatchArea | None = None, for_match: bool = False)`. Com `for_match=True`:
  - mostra no topo dois botões de opção, **Relógio (recomendado)** marcado por padrão e **Código da partida**, cada um com sua explicação (textos exatos da spec, 6.5);
  - **Testar** mostra `15:17` (relógio, formatado `M:SS` ou `H:MM:SS`) ou o código, ou `region.no_clock` / `region.no_code`;
  - não mostra a lista de linhas do killfeed;
  - `selected_match() -> MatchArea | None`.

Textos novos em `i18n.py` (pt / en): `match.clock` "Relógio (recomendado)" / "Clock (recommended)"; `match.clock_hint` "Fica sempre no mesmo lugar e não é coberto pela live." / "Always in the same place and not covered by the stream overlay."; `match.code` "Código da partida" / "Match code"; `match.code_hint` "Use só se o relógio não aparecer. Costuma ser pequeno e pode ficar coberto pela sobreposição da live." / "Use only if the clock is not shown. It is usually small and may be covered by the stream overlay."; `region.no_clock` "Não li um relógio aqui" / "No clock read here"; `region.no_code` "Não li um código aqui" / "No code read here"; `match.title` "Marcar relógio da partida" / "Mark the match clock".

- [ ] **Step 1: Write the failing tests** — relógio vem marcado por padrão; com um leitor falso que devolve `"15:17"`, Testar mostra `15:17`; trocando para código e lendo `"PARTIDA: 1977254"`, mostra `1977254`; `selected_match()` devolve o tipo e a área desenhada; sem leitura, mostra o texto de "não li".
- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** `pytest tests/gui/test_region.py tests/test_i18n.py -q` → PASS (o teste de i18n confere que pt e en têm as mesmas chaves)
- [ ] **Step 5: Commit** — `feat: mark the match clock or code`

---

### Task 7: Janela principal e exportação

**Files:**
- Modify: `src/hadec/gui/main_window.py`, `src/hadec/gui/result_dialog.py`, `src/hadec/gui/widgets.py` (se `mode_options` mudar), `src/hadec/i18n.py`
- Test: `tests/gui/test_main_window.py`, `tests/gui/test_result.py`

**Interfaces:**
- Consumes: Tasks 3, 4, 6; `_new_reader(device)` de `main_window.py`.
- Produces:
  - No grupo de cortes: `self.split` (caixa **Separar por partida**), `self.match_button` (**Marcar relógio…**, abre a Task 6 e grava em `session.match_area`), `self.whole` (caixa **Partida inteira**, ativa só com `split` ligado, grava `settings.whole_match`). Texto ao lado do botão: área marcada ou "relógio não marcado".
  - `ExportDialog(session, items, parent, export=export, export_matches=export_matches, look=None)` — com `session.split`, a tarefa em segundo plano primeiro mostra "Separando partidas…" e usa 10 % do progresso para `session.match_jobs(items, look or video_look(info, area, reader), cancelled)`; depois chama `export_matches` (90 %). Sem partidas, exporta como hoje e mostra o aviso `export.no_matches`. Cancelado durante a separação, nada é gravado.
  - A mensagem final acrescenta `export.matches` ("{n} partidas" / "{n} matches").

Textos novos: `main.split` "Separar por partida" / "Split by match"; `main.match_button` "Marcar relógio…" / "Mark clock…"; `main.match_missing` "relógio não marcado" / "clock not marked"; `main.whole` "Partida inteira" / "Whole match"; `export.splitting` "Separando partidas…" / "Splitting matches…"; `export.no_matches` "Não achei o relógio; os clipes ficaram direto na pasta." / "No clock found; the clips were saved straight in the folder."; `export.matches`; `problem.no_match_area` "Marque o relógio da partida ou desligue Separar por partida." / "Mark the match clock or turn off Split by match."

- [ ] **Step 1: Write the failing tests** — `whole` desativado com `split` desligado; ligar `split` sem área impede analisar/exportar com `problem.no_match_area`; perfil salvo guarda `split` e a área; `ExportDialog` com `look` e `export_matches` falsos cria uma tarefa que chama `export_matches` com os jobs; sem partidas, chama `export` e mostra o aviso; cancelar na separação não chama nenhum dos dois.
- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** a suíte inteira `QT_QPA_PLATFORM=offscreen .venv/Scripts/python -m pytest -q` → todos passam
- [ ] **Step 5: Commit** — `feat: split by match in the main window`

---

### Task 8: Tutorial e conferência na VOD

**Files:**
- Modify: `docs/TUTORIAL.md`, `docs/TUTORIAL.en.md`
- Create (local, fora do Git): anotações na pasta temporária da sessão

- [ ] **Step 1:** Nova seção nos dois tutoriais, depois de "Ajuste os cortes": como ligar **Separar por partida**, marcar o relógio (e por que ele é melhor que o código), o nome das pastas com a data do corte e a opção **Partida inteira**. Sem imagens novas, ou só com o vídeo gerado e nomes inventados.
- [ ] **Step 2:** Abrir o app com a análise salva da VOD do usuário, marcar o relógio, exportar para uma pasta temporária fora do repositório e conferir: número de partidas, kills em cada pasta e começo/fim de uma partida inteira olhando o vídeo. Anotar só os resultados (contagens e tempos), sem nicks.
- [ ] **Step 3:** Rodar a suíte inteira → todos passam.
- [ ] **Step 4: Commit** — `docs: split by match in the tutorial`
