# Interface moderna: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remontar a tela principal no modelo C (prévia de trabalho da VOD à esquerda, ajustes à direita) e dar o mesmo visual moderno às outras janelas, continuando em Qt Widgets.

**Architecture:** Um componente novo, `PreviewPanel` (`src/hadec/gui/preview.py`), junta o que hoje está na janela de marcar área: quadro da VOD, barra de tempo, retângulos do killfeed e do relógio, **Testar**. A janela principal passa a montar o cabeçalho, a prévia, a coluna de ajustes e o rodapé, mantendo os nomes dos campos que os testes e o resto do código já usam. `RegionDialog` sai depois que nada mais depende dele. O visual vem do `style.py` (QSS) e de uma chave de ligar/desligar própria (`Switch`).

**Tech Stack:** Python 3.13, PySide6 6.12 (Qt Widgets), pytest + pytest-qt (`QT_QPA_PLATFORM=offscreen`).

**Spec:** `docs/superpowers/specs/2026-12-02-interface-moderna-design.md`

## Global Constraints

- Continuar em Qt Widgets; nada de QML.
- Cores de hoje (`style.py`: fundo escuro, `ACCENT = "#e0a94a"`); killfeed em âmbar (`ACCENT`), relógio em verde (`GOOD = "#7fd08a"`).
- Blocos com cantos de **12 px**, campos com **8 px**.
- Fonte "Segoe UI Variable" quando existir, senão "Segoe UI".
- Janela principal abre com cerca de **1100×720** e cabe em **1366×768** (área útil 1366×728).
- Nada muda no que é salvo (configurações, perfis, análises) nem na análise e na exportação.
- Toda função que existe hoje continua existindo: arrastar a VOD, perfis, abrir análise anterior, testar a leitura, cancelar, ver o resultado e cortar, mensagens de problema.
- Textos em pt e en no `i18n.py`, com as mesmas chaves nos dois.
- Imagens de docs só com vídeo gerado e nomes inventados; nada de VOD real, nick real ou caminho local.
- Commits terminam com `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Suíte: `QT_QPA_PLATFORM=offscreen .venv/Scripts/python -m pytest -q`.

## Review Focus

1. Arrastar a barra de tempo rápido numa VOD longa: só o último quadro pedido aparece e a janela não trava. → Task 3 (`test_fast_scrub_shows_only_last_frame`).
2. Clicar **Testar** e logo mudar o instante ou a área: o resultado antigo não aparece. → Task 3 (`test_old_test_result_is_dropped`).
3. Analisar enquanto a prévia carrega um quadro: a prévia fica bloqueada junto com os ajustes e nada quebra. → Task 4 (`test_preview_is_locked_while_running`).
4. Abrir uma análise anterior cuja VOD foi movida: a prévia volta ao estado vazio sem erro, e o pedido de localizar a VOD continua igual. → Task 4 (`test_missing_video_shows_empty_preview`).
5. Janela em inglês numa tela de 1366×768: nenhum campo cortado. → Task 4 (`test_window_fits_small_screen` com pt e en).

---

### Task 1: Visual novo e chave de ligar/desligar

**Files:**
- Modify: `src/hadec/gui/style.py`, `src/hadec/gui/widgets.py`
- Test: `tests/gui/test_style.py`, `tests/gui/test_widgets.py`

**Interfaces:**
- Produces:
  - `class Switch(QCheckBox)` em `widgets.py`: mesma API do `QCheckBox` (`isChecked`, `setChecked`, `toggled`), desenha uma pílula de 30×16 px com bolinha (ligada: `ACCENT` com bolinha `ON_ACCENT` à direita; desligada: `LINE` com bolinha `MUTED` à esquerda; desabilitada: cores com 50 % de opacidade), texto à direita, foco com contorno `ACCENT`.
  - `style.CARD = "card"`: `QFrame` com `objectName == "card"` recebe fundo `PANEL`, borda `LINE`, raio 12 px, padding 12 px.
  - `QLabel[section="true"]`: título de bloco, 8.5pt, maiúsculas, `MUTED`, letter-spacing 0.06em.
  - Campos (`QLineEdit`, `QDoubleSpinBox`, `QComboBox`, `QPushButton`) com raio 8 px; `QGroupBox` com raio 12 px.
  - `style.font_family() -> str` devolve `"Segoe UI Variable"` se `QFontDatabase.hasFamily` disser que existe, senão `"Segoe UI"`; `apply()` usa essa fonte.

- [ ] **Step 1: Write the failing tests**

```python
def test_switch_toggles_on_click(qtbot):
    s = Switch("Separar por partida")
    qtbot.addWidget(s); s.show()
    qtbot.mouseClick(s, Qt.MouseButton.LeftButton)
    assert s.isChecked()
    assert s.sizeHint().width() >= 30 + 8

def test_switch_keeps_accessible_text(qtbot):
    s = Switch("Juntar kills próximas")
    assert s.text() == "Juntar kills próximas"

def test_sheet_has_cards_and_rounder_fields():
    assert "QFrame#card" in style.SHEET and "border-radius: 12px" in style.SHEET
    assert "border-radius: 8px" in style.SHEET

def test_font_family_falls_back(monkeypatch):
    monkeypatch.setattr(style.QFontDatabase, "hasFamily", staticmethod(lambda name: False))
    assert style.font_family() == "Segoe UI"
```

- [ ] **Step 2: Run to verify they fail** — `pytest tests/gui/test_widgets.py tests/gui/test_style.py -q` → FAIL (`Switch`/`font_family` não existem)
- [ ] **Step 3: Implement** `Switch` (sobrescreve `paintEvent`, `sizeHint`, `hitButton` para aceitar clique em toda a área) e as mudanças no `SHEET`.
- [ ] **Step 4: Run** → PASS, e `pytest tests/gui -q` continua passando
- [ ] **Step 5: Commit** — `feat: rounder style and a switch control`

---

### Task 2: Retângulos com cor e etiqueta na prévia

**Files:**
- Create: `src/hadec/gui/preview.py` (recebe `RegionView`, movido de `region_dialog.py`; `region_dialog.py` passa a importá-lo de lá)
- Test: `tests/gui/test_preview.py` (os testes de `RegionView` saem de `test_region.py` e vêm para cá)

**Interfaces:**
- Produces, em `RegionView`:
  - `set_active_style(color: str, label: str) -> None` — cor e etiqueta do retângulo que o arrasto edita.
  - `set_passive(region: Region | None, color: str = "", label: str = "") -> None` — outro retângulo, só desenhado.
  - `clear_image() -> None` — volta ao estado sem imagem (`has_image()` falso).
  - Comportamento atual de arrasto, `region()`, `set_region()`, `changed` e faixas pretas sem mudança.

- [ ] **Step 1: Write the failing tests**

```python
def test_passive_region_is_not_edited_by_drag(qtbot):
    v = view(qtbot)
    v.set_passive(Region(.4, 0, .2, .1), style.GOOD, "Relógio")
    drag(qtbot, v, (1, 1), (480, 270))
    near(v.region(), 0, 0, .5, .5)
    assert v.passive() == (Region(.4, 0, .2, .1), style.GOOD, "Relógio")

def test_clear_image(qtbot):
    v = view(qtbot)
    v.clear_image()
    assert not v.has_image() and v.image() is None
```

(`passive()` devolve a tupla guardada; o desenho em si é conferido nas imagens da Task 6.)

- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement** — mover `RegionView` para `preview.py`, acrescentar os três métodos e desenhar a etiqueta num retângulo cheio da cor, logo abaixo da área.
- [ ] **Step 4: Run** `pytest tests/gui/test_preview.py tests/gui/test_region.py -q` → PASS
- [ ] **Step 5: Commit** — `refactor: region view with colored, labeled areas`

---

### Task 3: Painel de prévia

**Files:**
- Modify: `src/hadec/gui/preview.py`, `src/hadec/i18n.py`
- Test: `tests/gui/test_preview.py` (traz para cá os testes de carregar quadro e testar leitura de `test_region.py` e `test_review_fixes_gui.py`, adaptados)

**Interfaces:**
- Consumes: `RegionView` (Task 2); `grab_frame`, `cut_out`, `group_lines`, `classify`, `read_mark`, `Jobs`.
- Produces: `class PreviewPanel(QWidget)`:
  - `__init__(reader_factory: Callable, parent=None)`
  - Sinais: `region_changed(object)` (Region), `match_changed(object)` (MatchArea), `choose_video()`.
  - `set_video(info: VideoInfo | None, time: float | None = None) -> None` — `None` mostra o estado vazio ("Arraste a VOD aqui" + botão **Escolher…** que emite `choose_video`); com vídeo, mostra nome, `1920×1080 · 60 fps · 2:51:52`, botão **Trocar vídeo…** e carrega o quadro em `time` (padrão: meio do vídeo).
  - `set_areas(region: Region | None, match: MatchArea | None, split: bool) -> None` — com `split` falso, esconde a escolha **Killfeed / Relógio** e o retângulo do relógio, e a edição fica no killfeed.
  - `set_reading(names: list[str], tolerance: float, ignored: list[str]) -> None` — usados por **Testar** no killfeed.
  - `current_time() -> float`
  - Componentes para testes: `view` (`RegionView`), `time` (`TimeSpin`), `slider`, `killfeed_option`, `clock_option` (botões de uma escolha segmentada), `match_kind` (`QComboBox` com `"clock"` = "Relógio (recomendado)" e `"code"` = "Código da partida", visível só com o relógio escolhido), `test_button`, `lines` (`QListWidget`, só no killfeed), `status` (texto do teste ou do carregamento), `choose_button`, `change_button`.
  - Arrastar com **Killfeed** escolhido emite `region_changed(Region)`; com **Relógio**, emite `match_changed(MatchArea(kind, region))`. Trocar `match_kind` também emite `match_changed` se já houver área.
  - Sem área marcada, a prévia mostra uma sugestão **tracejada** (killfeed: `SUGGESTION = Region(0, 0.17, 0.25, 0.25)`; relógio: `MATCH_SUGGESTION = Region(0.46, 0.005, 0.08, 0.04)`). A sugestão não é emitida nem salva: só vale depois que o usuário arrastar. Até lá, o rodapé continua mostrando "Marque a área do killfeed", como hoje. **Testar** funciona sobre a sugestão, para o usuário ver se ela já serve.

Textos novos (pt / en): `preview.empty` "Arraste a VOD aqui" / "Drop the VOD here"; `preview.change` "Trocar vídeo…" / "Change video…"; `preview.adjust` "Ajustar:" / "Adjust:"; `preview.killfeed` "Killfeed" / "Kill feed"; `preview.clock` "Relógio" / "Clock"; `preview.span_from` "Analisar de" / "Analyze from"; `preview.span_to` "até" / "to". Os textos de `match.*` e `region.*` existentes são reaproveitados.

- [ ] **Step 1: Write the failing tests**

```python
def test_empty_preview_asks_for_a_video(qtbot):
    p = panel(qtbot)
    with qtbot.waitSignal(p.choose_video):
        p.choose_button.click()
    assert not p.view.has_image() and not p.test_button.isEnabled()

def test_loads_middle_frame_without_blocking(qtbot, sample_video):
    p = panel(qtbot); p.set_video(probe(sample_video()))
    qtbot.waitUntil(p.view.has_image, timeout=10000)
    assert p.current_time() == pytest.approx(15, abs=0.6)

def test_fast_scrub_shows_only_last_frame(qtbot, sample_video):   # Review Focus 1
    ...  # muda time 5 vezes seguidas; espera; confere que o quadro mostrado é o do último instante
           # (pixel do testsrc2 muda com o tempo: compara com grab_frame no último instante)

def test_drag_on_killfeed_emits_region(qtbot, sample_video):
    p = loaded(qtbot, sample_video)
    with qtbot.waitSignal(p.region_changed) as got:
        drag(qtbot, p.view, ...)
    assert isinstance(got.args[0], Region)

def test_clock_only_with_split(qtbot, sample_video):
    p = loaded(qtbot, sample_video)
    p.set_areas(AREA, None, split=False)
    assert not p.clock_option.isVisible() and p.view.passive()[0] is None
    p.set_areas(AREA, MatchArea(CLOCK, Region(.4, 0, .2, .1)), split=True)
    assert p.clock_option.isVisible()

def test_drag_on_clock_emits_match_area(qtbot, sample_video):
    p = loaded(qtbot, sample_video); p.set_areas(AREA, None, split=True)
    p.clock_option.click()
    p.match_kind.setCurrentIndex(p.match_kind.findData("code"))
    with qtbot.waitSignal(p.match_changed) as got:
        drag(qtbot, p.view, ...)
    assert got.args[0].kind == CODE

def test_test_reads_killfeed_lines(qtbot, sample_video):   # vindo de test_region.test_test_button
def test_test_reads_the_clock(qtbot, sample_video):         # "I5:l7" → "Lido: 15:17"
def test_nothing_read_says_so(qtbot, sample_video):         # "ALMAS" → "Não li um relógio aqui."
def test_old_test_result_is_dropped(qtbot, sample_video):   # Review Focus 2, vindo de test_review_fixes_gui
def test_reader_error_is_text(qtbot, sample_video):         # vindo de test_region
```

- [ ] **Step 2: Run to verify they fail** → FAIL (`PreviewPanel` não existe)
- [ ] **Step 3: Implement `PreviewPanel`** reaproveitando de `RegionDialog` a lógica de pedidos numerados (`_request`, `_test_request`, `_frame_ready`), o `QTimer` de 200 ms e o teste em segundo plano.
- [ ] **Step 4: Run** `pytest tests/gui/test_preview.py tests/test_i18n.py -q` → PASS
- [ ] **Step 5: Commit** — `feat: working preview panel`

---

### Task 4: Tela principal no modelo C

**Files:**
- Modify: `src/hadec/gui/main_window.py`, `src/hadec/i18n.py`
- Test: `tests/gui/test_main_window.py`, `tests/gui/test_review_fixes_gui.py`, `tests/gui/test_style.py`

**Interfaces:**
- Consumes: `PreviewPanel` (Task 3), `Switch` e o estilo (Task 1).
- Produces: `MainWindow` com
  - **Cabeçalho**: rótulo "HADEC"; à direita "Perfil:" + `self.profile` e um botão `self.settings_button` (⚙ Configurações) que chama `open_settings`. A barra de menus (Arquivo, Configurações) continua igual.
  - **Esquerda**: `self.preview` (`PreviewPanel`) e, abaixo, **Analisar de** `self.start` / **até** `self.end`.
  - **Direita** (`QScrollArea` com blocos `QFrame#card`): Jogador (`self.nickname`, `self.aliases`, `self.tolerance`), Cortes (`self.before`, `self.after`, `self.mode`, `self.merge`, `self.split`, `self.whole` — os três últimos como `Switch`), Pasta de saída (`self.output` + botão).
  - **Rodapé**: `self.problems`, `self.result_label` + `self.result_button`, `self.progress`, `self.eta`, `self.cancel_button`, botão **Salvar perfil…** (`self.save_profile_button`), `self.analyze_button`.
  - `self.form`: widget que contém prévia, intervalo e coluna da direita (fica desabilitado durante a análise, como hoje).
  - Removidos: `edit_region`, `edit_match`, `region_button`, `region_label`, `match_button`, `match_label`, `video_info`. `self.video` (caminho) deixa de existir na tela; o nome do arquivo aparece na prévia.
  - Sinais da prévia: `region_changed` → `set_region`; `match_changed` → `set_match_area`; `choose_video` → `choose_video`. `load()` chama `preview.set_video`, `preview.set_areas`, `preview.set_reading`.
  - `fit(self, 1100, 720, centre=True)`.

- [ ] **Step 1: Write/adapt the failing tests**

```python
def test_window_has_preview_and_side_panel(make, sample_video):
    w = make(ready=sample_video())
    assert w.preview.isVisible() and isinstance(w.split, Switch) and isinstance(w.merge, Switch)

def test_preview_area_sets_session_region(make, sample_video, qtbot):
    w = make(ready=sample_video()); qtbot.waitUntil(w.preview.view.has_image, timeout=10000)
    w.preview.region_changed.emit(Region(.1, .2, .3, .3))
    assert w.session.region == Region(.1, .2, .3, .3) and w.analyze_button.isEnabled()

def test_split_shows_clock_in_preview(make, sample_video):
    w = make(ready=sample_video())
    w.split.setChecked(True)
    assert w.preview.clock_option.isVisible()
    assert "relógio" in w.problems.text().casefold()

def test_preview_is_locked_while_running(make, sample_video, qtbot):   # Review Focus 3
    # análise falsa parada no meio: preview, start/end e coluna da direita desabilitados; depois de cancelar, habilitados

def test_missing_video_shows_empty_preview(make, tmp_path, monkeypatch):   # Review Focus 4
    # abre análise salva com caminho de VOD inexistente; preview sem imagem e com o botão Escolher

@pytest.mark.parametrize("language", ["pt", "en"])
def test_window_fits_small_screen(make, language):   # Review Focus 5
    w = make(settings=replace(Settings.defaults(), language=language))
    hint = w.minimumSizeHint()
    assert hint.width() <= 1366 and hint.height() <= 728
```

Adaptações: `test_split_without_clock_blocks` e `test_match_dialog_result_is_used` passam a usar `w.preview.match_changed.emit(...)` em vez de `match_label`/`match_button`; `test_dialogs_are_released` deixa de chamar `edit_region`; `test_fields_have_accessible_names` inclui os componentes da prévia (tirando `RegionDialog` só na Task 5).

- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement**
- [ ] **Step 4: Run** a suíte inteira → todos passam
- [ ] **Step 5: Commit** — `feat: main window with video preview`

---

### Task 5: Tirar a janela de marcar área e alinhar as outras janelas

**Files:**
- Modify: `src/hadec/gui/region_dialog.py` (removido), `src/hadec/gui/settings_dialog.py`, `src/hadec/gui/result_dialog.py`, `src/hadec/gui/review.py`, `src/hadec/i18n.py` (chaves que ficaram sem uso: `main.region_button`, `main.match_button`, `main.region_set`, `main.region_missing`, `main.match_set`, `main.match_missing`, `main.match_clock`, `main.match_code`, `region.title`, `region.hint`, `region.use`, `match.title`, `match.hint`)
- Test: `tests/gui/test_region.py` (removido; o que sobrou já está em `test_preview.py`), `tests/gui/test_settings_dialog.py`, `tests/gui/test_style.py`, `tests/test_i18n.py`

**Interfaces:**
- Produces: na janela de configurações, `subfolder` e `merge` viram `Switch`. As janelas de resultado, exportação e revisão usam blocos `QFrame#card` onde hoje há grupos ou painéis soltos, sem mudar a ordem dos componentes.

- [ ] **Step 1: Write the failing tests**

```python
def test_settings_use_switches(make):
    d = make()
    assert isinstance(d.subfolder, Switch) and isinstance(d.merge, Switch)

def test_no_unused_texts():
    # toda chave de TEXTS aparece em algum arquivo de src/hadec (tr("chave"), plural(..., "chave") ou prefixos error./problem.)
```

- [ ] **Step 2: Run to verify they fail** → FAIL
- [ ] **Step 3: Implement** — remover `region_dialog.py` e as chaves sem uso; trocar os checkboxes; envolver os blocos em `QFrame#card`.
- [ ] **Step 4: Run** a suíte inteira → todos passam; `grep -r "region_dialog\|RegionDialog" src tests` → nada
- [ ] **Step 5: Commit** — `refactor: drop the area dialog and restyle the other windows`

---

### Task 6: Conferência visual, tutorial e imagens

**Files:**
- Modify: `docs/TUTORIAL.md`, `docs/TUTORIAL.en.md`, `docs/img/*.png`, `README.md`, `README.en.md` (se citarem a janela de área)
- Script de imagens: na pasta temporária da sessão (fora do Git), adaptado do `tut.py` anterior

- [ ] **Step 1:** Gerar imagens da janela principal (vazia, com vídeo, com relógio), da revisão, das configurações, da pergunta e da exportação, em pt e en, com o vídeo sintético e nomes inventados. Olhar cada uma: nada cortado, retângulos com etiqueta, chaves legíveis, foco visível.
- [ ] **Step 2:** Tutorial nos dois idiomas: a seção "Marque a área do killfeed" e "Separar por partida" passam a descrever a prévia (escolher o instante, arrastar, **Killfeed / Relógio**, **Testar**). Substituir `2-area-*.png` por uma imagem da prévia e atualizar `1-*.png`, `6-*.png`.
- [ ] **Step 3:** Varredura antes do commit: nenhum nick real, caminho do usuário ou quadro de VOD real nos arquivos novos (`grep` com a lista de nicks conhecidos e o nome de usuário do Windows).
- [ ] **Step 4:** Abrir o app de verdade (não offscreen) numa janela de 1366×768 e conferir com os olhos.
- [ ] **Step 5:** Suíte inteira → todos passam.
- [ ] **Step 6: Commit** — `docs: tutorial and pictures for the new interface`
