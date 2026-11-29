# HADEC, plano 2: interface — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um programa de janela, em português e inglês, que usa o motor para analisar, perguntar, revisar e exportar kills.

**Architecture:** Regras e estado ficam em módulos sem Qt (`settings`, `session`, `i18n`), testáveis sozinhos. As telas em `hadec.gui` só mostram o estado. Análise e exportação rodam em `QThread`, com progresso e cancelamento por sinais.

**Tech Stack:** O do plano 1, mais PySide6 (Essentials e Addons) e pytest-qt.

**Spec:** `docs/superpowers/specs/2026-11-29-cortador-kills-deadlock-design.md` (seções 7, 9 e 10)

## Global Constraints

- Título da janela: `HADEC - Deadlock vod cut`. Configurações em `%APPDATA%\HADEC`.
- Windows 10 (22H2) e 11, 64 bits. A branch parte de `feat/motor`.
- Padrões: 8,0 s antes; 4,0 s depois; 0 a 60 em passos de 0,5; junção ligada; tolerância 80; 2 quadros/s; decodificação Automático (CPU); saída em clipes; subpasta por VOD desligada.
- Analisar fica bloqueado sem vídeo válido, nickname, área marcada e pasta de saída existente e gravável.
- Nada é exportado antes da resposta à pergunta. O original nunca é alterado nem sobrescrito.
- Mudar segundos na revisão não repete a análise.
- Todo texto visível vem de `tr()`; português e inglês têm as mesmas chaves.
- Sem telemetria nem acesso à internet em uso. Testes não usam VODs nem imagens de streamers.
- Nada é publicado neste plano.

## Review Focus

1. Fechar a janela durante análise ou exportação: pergunta, cancela, espera e não deixa FFmpeg nem temporários (Tarefa 6).
2. Configuração corrompida ou de versão futura: abre com os padrões e guarda o arquivo ruim como cópia (Tarefa 2).
3. VOD movida ou apagada depois da análise: pede o novo local, sem perder as kills (Tarefa 8).
4. Pasta de saída removida entre análise e exportação: pede outra, sem perder o resultado (Tarefa 7).
5. Tela com escala de 150% ou janela pequena: a área marcada continua correta (Tarefa 5).

## Arquivos

```text
src/hadec/settings.py          configurações e perfis
src/hadec/session.py           estado da análise: validação, escolha, cortes
src/hadec/i18n.py              textos em português e inglês
src/hadec/gui/app.py           inicialização
src/hadec/gui/worker.py        tarefas em segundo plano
src/hadec/gui/main_window.py   tela principal
src/hadec/gui/region_dialog.py marcar a área e Testar
src/hadec/gui/result_dialog.py pergunta de corte e resultado da exportação
src/hadec/gui/review.py        tela de revisão e player
src/hadec/gui/settings_dialog.py
tests/gui/                     testes com pytest-qt, QT_QPA_PLATFORM=offscreen
```

---

### Task 1: Pendências do motor que afetam a interface

**Files:** Modify `src/hadec/media.py`, `feed.py`, `analyze.py`, `export.py`, `project.py`, `cuts.py`, `cli.py`; Create `tests/test_gui_needs.py`

**Interfaces (Produces):**
- `MediaError(message: str, code: str = "error", **params)` com atributos `code` e `params`; `str(e)` continua a mensagem em português. Códigos: `tool_missing`, `unreadable`, `not_video`, `decode_failed`, `damaged`, `truncated`, `gpu_failed`, `no_folder`, `disk_space`, `no_permission`, `bad_project`, `project_target`, `output_mismatch`, `internal`
- `Notice(code: str, params: dict)` em `models.py`; `Result.warnings` e `ExportReport.warnings` passam a `list[Notice]`; `ExportReport.failures` a `list[tuple[str, Notice]]`. Projetos gravados passam à versão 2 e leem a versão 1.
- `grab_frame(info: VideoInfo, time: float) -> np.ndarray` (BGR, tamanho original) em `frames.py`
- `clip_name(player, index, cut, pattern: str = DEFAULT_PATTERN) -> str`; `DEFAULT_PATTERN = "{jogador}_{n}_{tempo}_{vitima}"`; `valid_pattern(p: str) -> bool` exige `{n}` e só esses campos
- `export(..., pattern: str = DEFAULT_PATTERN)`

- [ ] **Step 1: Testes que falham**
  - `test_unexpected_error_keeps_kills`: leitor que lança `RuntimeError` depois de uma kill → `completed is False`, kill mantida, aviso `internal`
  - `test_unreadable_target_is_doubtful`: autor do jogador com alvo só de números → kill com `confirmed is False`; número seguido de objetivo ignorado continua sem kill; linha só com ícone continua sem kill
  - `test_joined_skips_bad_part`: uma parte falha → vídeo único sai com as outras e 1 falha informada
  - `test_project_path_is_absolute`: `probe` de caminho relativo salva caminho absoluto
  - `test_project_v1_opens`
  - `test_cleanup_lock_keeps_report`: `TemporaryDirectory` com `ignore_cleanup_errors=True`
  - `test_bad_fps`: `--fps 0` e `-1` saem com código 2
  - `test_grab_frame`: forma `(720, 1280, 3)` e conteúdo igual ao de `iter_crops` no mesmo instante
  - `test_pattern`: `clip_name("F", 1, cut, "{n} - {vitima}") == "01 - MUSO.mp4"`; `valid_pattern("{x}")` e `valid_pattern("{jogador}")` falsos
- [ ] **Step 2:** Rodar `pytest tests/test_gui_needs.py -v`. Esperado: FAIL. **Step 3:** Implementar. **Step 4:** `pytest -v`, esperado tudo PASS; commit `feat: engine changes needed by the interface`.

### Task 2: Configurações e perfis

**Files:** Create `src/hadec/settings.py`, `tests/test_settings.py`

**Interfaces (Produces):**
- `Profile(name: str, nickname: str, aliases: list[str], tolerance: float, region: Region | None, before: float, after: float)`
- `Settings(output: Path | None, subfolder: bool, before: float, after: float, merge: bool, mode: "clips"|"joined"|"both", decode: "auto"|"gpu"|"cpu", fps: float, tolerance: float, ignored: list[str], pattern: str, language: "pt"|"en", profiles: list[Profile], last_profile: str | None)`; `Settings.defaults()` (idioma do Windows; inglês se não for português)
- `settings_path() -> Path`; `load(path) -> tuple[Settings, bool]` (bool = foi preciso restaurar); `save(path, settings) -> None` (grava em temporário e renomeia); `export_profiles(path, profiles)`; `import_profiles(path, existing) -> list[Profile]` (nome repetido ganha ` (2)`)

- [ ] **Step 1: Testes que falham:** ida e volta; padrões exatos das Global Constraints; JSON inválido e `"version": 99` → padrões, `True` e cópia `settings.json.bak`; valores fora do limite (antes = 90) voltam ao padrão daquele campo; campo desconhecido é ignorado; importar arquivo que não é de perfis → `MediaError("bad_project")` sem mudar os existentes; nome repetido.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. **Step 4:** PASS; commit `feat: settings and profiles`.

### Task 3: Textos

**Files:** Create `src/hadec/i18n.py`, `tests/test_i18n.py`

**Interfaces (Produces):** `set_language("pt"|"en")`; `tr(key: str, **params) -> str`; `plural(n: int, key: str) -> str` (chaves `key.one` e `key.many`); `notice(n: Notice) -> str`; `summary_text(player, kills, clips, completed) -> str`

- [ ] **Step 1: Testes que falham:** mesmas chaves nos dois idiomas; mesmos parâmetros em cada par; toda chave usada em `src/hadec/gui` existe (busca por `tr("...")` no código); todo código de `MediaError` tem texto `error.<código>`; `summary_text` em português igual a `summary` do plano 1 e, em inglês, `"ALECRIM got 14 kills: 12 confirmed and 2 doubtful (13 clips)."`; chave inexistente lança `KeyError`.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar; `cli.summary` passa a usar `summary_text`. **Step 4:** PASS; commit `feat: Portuguese and English texts`.

### Task 4: Sessão

**Files:** Create `src/hadec/session.py`, `tests/test_session.py`

**Interfaces (Produces):** classe `Session`:
- `problems() -> list[str]` (códigos: `no_video`, `no_nickname`, `no_region`, `no_output`, `output_not_writable`, `bad_range`); `options() -> Options`
- `set_result(result)`; `items: list[Item]`, com `Item(kill, before, after, selected)`; confirmadas começam marcadas e duvidosas não
- `add_manual(time: float) -> Item` (alvo `""`, confirmada, marcada, nome de arquivo com `manual`); `remove_manual(item)`
- `select(which: "all"|"confirmed"|"marked") -> list[Item]`; `cuts(items) -> list[Cut]`; `clip_count(which) -> int`; `output_folder() -> Path` (com subpasta por VOD, se ligada)
- `save()` e `open(path)`: análise em `%APPDATA%\HADEC\analises\<nome da VOD>-<8 caracteres do hash do caminho>.json`, incluindo itens, segundos e marcações

- [ ] **Step 1: Testes que falham:** cada problema isolado; sem problemas com tudo preenchido; marcação inicial; `all` inclui duvidosas mesmo desmarcadas; `confirmed` só confirmadas; `marked` segue a marcação; mudar `before` de um item muda só o corte dele e não chama `analyze`; 2 kills próximas → `clip_count == 1` com junção e 2 sem; manual nas bordas do vídeo é limitada; salvar e abrir preserva segundos, marcações e manuais; subpasta criada só na exportação.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar sem importar Qt. **Step 4:** PASS; commit `feat: analysis session`.

### Task 5: Marcar área e Testar

**Files:** Create `src/hadec/gui/__init__.py`, `src/hadec/gui/region_dialog.py`, `tests/gui/test_region.py`

**Interfaces (Produces):** `RegionView(QWidget)` com `set_image(np.ndarray)`, `region() -> Region | None`, `set_region(Region)` e sinal `changed`; `RegionDialog(info, region, names, tolerance, ignored, reader_factory)` com instante ajustável, `selected() -> Region | None` e botão Testar, que lista recorte, textos lidos e cada linha como kill, morte, objetivo ou outra

- [ ] **Step 1: Testes que falham:** arrastar com o mouse na metade esquerda de uma imagem 1920x1080 mostrada em 960x540 → `Region(0, 0, 0.5, ...)` com erro de até 0,005; o mesmo em escala 1,5 e em janela com faixas pretas (letterbox); arrastar de baixo para cima funciona; área menor que 2% é recusada; redimensionar mantém a área; Testar com leitor falso mostra `ALECRIM → MUSO` como kill e `MUSO → ALECRIM` como morte; erro do leitor aparece como texto, sem fechar.
- [ ] **Step 2:** Rodar `pytest tests/gui/test_region.py -v`, esperado FAIL. **Step 3:** Implementar; imagem vem de `grab_frame`; leitura em segundo plano. Sugestão inicial da área: `Region(0, 0.17, 0.25, 0.25)`, que o usuário confirma. **Step 4:** PASS; commit `feat: kill feed area selection`.

### Task 6: Segundo plano e tela principal

**Files:** Create `src/hadec/gui/worker.py`, `src/hadec/gui/main_window.py`, `src/hadec/gui/app.py`, `tests/gui/test_main_window.py`; Modify `pyproject.toml` (dependência `PySide6`, extra `pytest-qt`, comando `hadec-gui`)

**Interfaces (Produces):** `Worker(function)` com sinais `progress(float)`, `done(object)`, `failed(object)` e método `cancel()`; `MainWindow(settings, settings_path, reader_factory=Reader, analyze=analyze)`; `main() -> int`

- [ ] **Step 1: Testes que falham:** título exato; Analisar bloqueado com cada problema e o motivo visível; liberado com tudo preenchido; arrastar um MP4 para a janela preenche o vídeo; vídeo inválido mostra erro e não troca o atual; trocar de perfil preenche nickname, área e segundos; progresso e tempo restante (`elapsed * (1 - p) / p`, só após 3%); Cancelar mantém as kills e chama a pergunta; GPU que falha pergunta antes de usar a CPU e, com "não", não analisa; fechar durante a análise pergunta e, com "sim", espera o trabalho terminar; a interface responde a um clique com a análise rodando; opções salvas ao fechar.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. O leitor do OCR é criado uma vez, em segundo plano. **Step 4:** PASS; commit `feat: main window`.

### Task 7: Pergunta e exportação

**Files:** Create `src/hadec/gui/result_dialog.py`, `tests/gui/test_result.py`; Modify `src/hadec/gui/main_window.py`

**Interfaces (Produces):** `ResultDialog(session)` com `choice: "all"|"confirmed"|"review"|"later"`; `ExportDialog(session, items, export=export)` com progresso, cancelar, resultado, falhas e botão Abrir pasta

- [ ] **Step 1: Testes que falham:** 12 confirmadas + 2 duvidosas mostram `Cortar todas (14)` e `Só confirmadas (12)`; só confirmadas escondem o segundo botão; fechar pela janela vale `later`; parcial mostra o aviso; sem kills não abre a pergunta, sugere Testar e lista os nomes mais lidos; `later` não exporta e o resultado fica salvo; `all` exporta as duvidosas; pasta removida pede outra e continua; falha de um clipe aparece com nome e motivo; avisos (não 16:9) aparecem; Abrir pasta chama `QDesktopServices` com a pasta certa.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. **Step 4:** PASS; commit `feat: cut question and export`.

### Task 8: Revisão

**Files:** Create `src/hadec/gui/review.py`, `tests/gui/test_review.py`; Modify `src/hadec/gui/main_window.py`

**Interfaces (Produces):** `ReviewWindow(session)`: tabela com marcação, horário, autor → vítima, confiança, antes, depois e início real (`real_start`, calculado em segundo plano); player (`QMediaPlayer` e `QVideoWidget`) com tocar, pausar, barra e ir para a kill; botões Adicionar kill aqui, Remover (só manuais), Marcar todas, Exportar

- [ ] **Step 1: Testes que falham:** marcação inicial; editar segundos atualiza item, início real e total de clipes sem chamar `analyze`; escolher uma linha leva o player a `kill.time - before`; adicionar na posição do player cria item marcado em ordem de horário; Exportar usa só as marcadas e fica bloqueado sem nenhuma; formato que o player não toca mostra aviso e a tabela segue funcionando; VOD ausente ao abrir análise pede o novo local e mantém itens e segundos, recusando um vídeo de duração diferente (mais de 1 s).
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. Abrir análise anterior fica no menu da tela principal. **Step 4:** PASS; commit `feat: review window`.

### Task 9: Tela de configurações

**Files:** Create `src/hadec/gui/settings_dialog.py`, `tests/gui/test_settings_dialog.py`; Modify `src/hadec/gui/main_window.py`

**Interfaces (Produces):** `SettingsDialog(settings)` com `result() -> Settings`

- [ ] **Step 1: Testes que falham:** todos os campos da seção Configurações do desenho aparecem e voltam iguais; Cancelar não muda nada; Restaurar padrões pede confirmação e mantém os perfis; padrão de nome inválido bloqueia OK e explica; objetivos ignorados, um por linha, sem linhas vazias; criar, renomear, apagar (com confirmação), exportar e importar perfis; trocar o idioma muda os textos da janela na hora.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. **Step 4:** PASS; commit `feat: settings screen`.

### Task 10: Aparência e aceitação

**Files:** Create `src/hadec/gui/style.py`, `docs/validation/2026-11-interface.md`; Modify telas

- [ ] **Step 1:** Aplicar um tema escuro próprio, com contraste de texto de pelo menos 4,5:1, foco visível, ordem de Tab coerente e nomes acessíveis nos campos. Sem arte do jogo nem logotipo da Valve. Verificar com teste de contraste sobre as cores de `style.py`.
- [ ] **Step 2:** Capturar as telas em português e inglês, a 100% e 150%, conferir que nada é cortado e mostrá-las ao usuário. **Aguardar a opinião dele sobre a aparência** antes de fechar.
- [ ] **Step 3: Aceitação com a VOD do usuário** (43:00 a 60:00): pela janela, as mesmas 4 kills, com clipes idênticos byte a byte aos do motor; cancelar no meio; adicionar uma kill manual; trocar segundos e exportar de novo. Medir memória durante a análise.
- [ ] **Step 4:** `pytest -v`, esperado tudo PASS; registrar o resultado; commit `feat: interface polish`.
