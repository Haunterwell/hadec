# HADEC, plano 1: motor de detecção e corte — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um motor, usável por linha de comando, que acha as kills de um jogador em uma VOD e exporta os cortes sem perda.

**Architecture:** O FFmpeg entrega recortes do killfeed em fluxo; o RapidOCR lê, funções puras classificam e acompanham as linhas, e o FFmpeg copia os trechos. Nenhum módulo depende de interface gráfica.

**Tech Stack:** Python 3.13, FFmpeg/FFprobe (LGPL), RapidOCR + ONNX Runtime, OpenCV, NumPy, RapidFuzz, pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-cortador-kills-deadlock-design.md`

## Divisão

1. **Este plano:** motor. Contém a validação obrigatória (Tarefa 4).
2. **Plano 2:** interface PySide6, perfis, configurações, idiomas e pasta de saída persistente.
3. **Plano 3:** PyInstaller, instalador Inno Setup, licenças, README e GitHub.

Os planos 2 e 3 são escritos depois da Tarefa 4, pois ela pode mudar a detecção.

## Global Constraints

- Nome: `HADEC - Deadlock vod cut`; pacote Python `hadec`.
- Windows 10 (22H2) e 11, 64 bits.
- Vídeo lido em fluxo, nunca carregado inteiro; o original nunca é alterado.
- Saída MP4 por cópia direta (`-c copy`); nunca sobrescreve.
- Padrões: 8,0 s antes; 4,0 s depois; limites 0 a 60, passos de 0,5; 2 quadros/s; ampliação 3x; janela de duplicata 10 s; junção ligada.
- Horários internos em segundos (`float`) desde o início do arquivo.
- Subprocessos recebem lista de argumentos, sem shell, e usam `CREATE_NO_WINDOW`.
- VODs e prints de streamers nunca entram no Git; testes usam imagens e vídeos gerados.
- Baixar FFmpeg exige confirmação do usuário na hora, com arquivo, fonte e tamanho.
- Nada é publicado neste plano.

## Review Focus

1. Dois abates no mesmo instante com vítimas de nomes parecidos: duas kills (Tarefa 7).
2. Caminhos com espaços, acentos e apóstrofo: exportação funciona, inclusive vídeo único (Tarefa 10).
3. VOD sem áudio: exporta sem erro (Tarefa 10).
4. Kill no começo ou fim do arquivo: corte limitado ao vídeo (Tarefa 9).
5. Decodificador falha no meio: kills anteriores são preservadas (Tarefa 8).

## Arquivos

```text
pyproject.toml, .gitignore
src/hadec/models.py      tipos de dados
src/hadec/media.py       localizar FFmpeg, ler informações e quadros-chave
src/hadec/frames.py      recortes do killfeed em fluxo
src/hadec/ocr.py         RapidOCR
src/hadec/names.py       comparação de nomes
src/hadec/feed.py        linhas do killfeed e classificação
src/hadec/tracker.py     duplicatas e confiança
src/hadec/analyze.py     análise completa
src/hadec/project.py     salvar e reabrir resultado
src/hadec/cuts.py        intervalos e nomes de arquivo
src/hadec/export.py      cópia, junção e conferência
src/hadec/cli.py         comandos
tests/                   um arquivo de teste por módulo; conftest.py gera vídeos
```

---

### Task 1: Projeto, tipos e leitura do arquivo

**Files:** Create `pyproject.toml`, `.gitignore`, `src/hadec/__init__.py`, `src/hadec/models.py`, `src/hadec/media.py`, `tests/conftest.py`, `tests/test_media.py`

**Interfaces:**
- Produces, em `models.py` (dataclasses imutáveis):
  - `Region(x: float, y: float, w: float, h: float)`, proporções de 0 a 1
  - `VideoInfo(path: Path, duration: float, width: int, height: int, fps: float, vcodec: str, acodec: str | None)`
  - `TextBox(text: str, x: float, y: float, w: float, h: float, score: float)`
  - `Kill(time: float, killer: str, target: str, confirmed: bool, frames: int, score: float)`
- Produces, em `media.py`:
  - `class MediaError(Exception)`
  - `find_tool(name: str) -> Path`: variável `HADEC_FFMPEG_DIR`, depois `vendor/ffmpeg/bin`, depois PATH; senão `MediaError`
  - `probe(path: Path) -> VideoInfo`
  - `keyframe_at_or_before(path: Path, time: float) -> float`
- Produces, em `conftest.py`: fixture `sample_video(audio: bool = True, name: str = "vod.mp4") -> Path`, 30 s, 1280x720, 30 fps, H.264, quadro-chave exato a cada 2 s, gerado por FFmpeg

- [ ] **Step 1:** `git init`, ambiente `.venv` com Python 3.13 e dependências. `.gitignore` cobre `.venv/`, `vendor/`, `samples/`, `*.mp4`, `*.mkv`, `*.webp`, `__pycache__/`. Para FFmpeg, pedir confirmação e obter a compilação LGPL win64 em `vendor/ffmpeg`. Se ela não tiver codificador H.264 para os testes, usar `h264_mf` (Windows).
- [ ] **Step 2: Testes que falham**

```python
def test_probe(sample_video):
    i = probe(sample_video())
    assert (i.width, i.height, i.vcodec) == (1280, 720, "h264")
    assert abs(i.duration - 30) < 0.2 and i.acodec == "aac"

def test_probe_without_audio(sample_video):
    assert probe(sample_video(audio=False)).acodec is None

def test_probe_invalid(tmp_path):
    p = tmp_path / "x.mp4"; p.write_bytes(b"nao e video")
    with pytest.raises(MediaError): probe(p)

def test_keyframe_never_after(sample_video):
    p = sample_video()
    for t in (0.0, 4.0, 5.3, 11.99):
        k = keyframe_at_or_before(p, t)
        assert k <= t + 0.001 and t - k < 2.05
```

- [ ] **Step 3:** Rodar `pytest tests/test_media.py -v`. Esperado: FAIL por importação.
- [ ] **Step 4:** Implementar. `keyframe_at_or_before` lê pacotes com FFprobe (`packet=pts_time,flags`) só na janela de 30 s antes, dobrando a janela até achar, e desconta o `start_time` do arquivo.
- [ ] **Step 5:** Rodar de novo. Esperado: PASS. Commit `feat: project setup and media probing`.

### Task 2: Quadros do killfeed em fluxo

**Files:** Create `src/hadec/frames.py`, `tests/test_frames.py`

**Interfaces:**
- Consumes: `Region`, `VideoInfo`, `find_tool`, `MediaError`
- Produces: `gpu_works(info: VideoInfo) -> bool`; `iter_crops(info, region: Region, start: float, end: float, fps: float = 2.0, gpu: bool = False) -> Iterator[tuple[float, np.ndarray]]` (BGR); `changed(previous: np.ndarray | None, current: np.ndarray) -> bool`

- [ ] **Step 1: Testes que falham**

```python
def test_times_and_shape(sample_video):
    info = probe(sample_video())
    got = list(iter_crops(info, Region(0, .2, .25, .2), 10, 14))
    assert [round(t, 1) for t, _ in got] == [10, 10.5, 11, 11.5, 12, 12.5, 13, 13.5]
    assert got[0][1].shape == (144, 320, 3)

def test_closing_early_stops_ffmpeg(sample_video):
    it = iter_crops(probe(sample_video()), Region(0, 0, 1, 1), 0, 30)
    next(it); it.close()   # não trava nem deixa processo aberto

def test_changed():
    a = np.zeros((50, 100, 3), np.uint8); b = a.copy(); b[10:20, 10:60] = 255
    assert changed(None, a) and not changed(a, a) and changed(a, b)
```

- [ ] **Step 2:** Rodar `pytest tests/test_frames.py -v`. Esperado: FAIL.
- [ ] **Step 3:** Implementar com `-ss` antes de `-i`, filtros `crop` e `fps`, saída `rawvideo` em pipe; horário = `start + n / fps`; dimensões pares. `stderr` lido em thread para não travar. Saída com código diferente de zero lança `MediaError` depois de entregar os quadros recebidos. GPU: `-hwaccel d3d11va -hwaccel_output_format d3d11` e `hwdownload,format=nv12`, para que a falha seja explícita; `gpu_works` decodifica 1 s assim.
- [ ] **Step 4:** Rodar de novo. Esperado: PASS. Commit `feat: stream kill feed crops`.

### Task 3: RapidOCR

**Files:** Create `src/hadec/ocr.py`, `tests/test_ocr.py`

**Interfaces:**
- Produces: `class Reader` com `__init__(scale: float = 3.0)` e `read(image: np.ndarray) -> list[TextBox]`, coordenadas na escala da imagem de entrada

- [ ] **Step 1: Teste que falha**

```python
def test_reads_drawn_names():
    img = np.full((60, 260, 3), 40, np.uint8)
    cv2.putText(img, "ALECRIM", (10, 35), cv2.FONT_HERSHEY_SIMPLEX, .5, (255,)*3, 1)
    boxes = Reader().read(img)
    b = next(b for b in boxes if b.text.upper() == "ALECRIM")
    assert b.x < 30 and 10 < b.y < 45

def test_blank_image():
    assert Reader().read(np.zeros((60, 260, 3), np.uint8)) == []
```

- [ ] **Step 2:** Rodar `pytest tests/test_ocr.py -v`. Esperado: FAIL.
- [ ] **Step 3:** Implementar com ampliação cúbica e os modelos que vêm no pacote, sem baixar nada em execução.
- [ ] **Step 4:** Rodar de novo. Esperado: PASS. Commit `feat: kill feed OCR`.

### Task 4: Validação em VOD real (PARADA OBRIGATÓRIA)

**Files:** Create `scripts/validate_vod.py`, `docs/validation/2026-11-validacao.md`

**Interfaces:** Consumes `probe`, `iter_crops`, `gpu_works`, `Reader`, `keyframe_at_or_before`

- [ ] **Step 1:** Pedir ao usuário um trecho MP4 de cerca de 10 minutos, o nickname e os horários das kills. Guardar em `samples/`. Sem o trecho, parar aqui.
- [ ] **Step 2:** O script recebe vídeo, área e nickname; grava em `samples/out/` os recortes e, em CSV, horário e textos lidos. Rodar a 2 e a 4 quadros/s.
- [ ] **Step 3:** Registrar: kills lidas em pelo menos um e em dois quadros; tempo de cada linha na tela; intervalo entre quadros-chave; cores das placas dos dois times; linhas que não são kill; espaço entre autor e alvo; "MATOU" em kill e assistência; tempo de análise em CPU e GPU.
- [ ] **Step 4:** Critério: o nickname é lido do lado esquerdo em pelo menos 95% das kills anotadas. Mostrar o resultado ao usuário e **aguardar sua confirmação**. Abaixo disso, rever a abordagem. Ajustar no desenho o que for diferente. Commit só do script e do relatório, sem imagens nem nicknames de terceiros.

### Task 5: Nomes

**Files:** Create `src/hadec/names.py`, `tests/test_names.py`

**Interfaces:** Produces `normalize(s: str) -> str`; `similarity(a: str, b: str) -> float` (0 a 100); `best_match(text: str, names: list[str]) -> float`; constantes `DEFAULT_TOLERANCE = 80.0`, `STRONG = 90.0`, `SAME_TARGET = 60.0`

- [ ] **Step 1: Testes que falham**

```python
def test_names():
    assert similarity("Alecrim", " ALECRIM ") == 100
    assert similarity("ALECRIM", "ALECR1M") >= 80
    assert similarity("ALECRIM", "TOMILHO") < 60
    assert similarity("MUSO", "MLISO") >= 60
    assert similarity("", "ALECRIM") == 0
    assert best_match("CUMIN13", ["ALECRIM", "cumin13"]) == 100
```

- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar com NFKC, `casefold`, remoção de espaços e `rapidfuzz.fuzz.ratio`. **Step 4:** Rodar, esperado PASS; commit `feat: name matching`.

### Task 6: Linhas e classificação

**Files:** Create `src/hadec/feed.py`, `tests/test_feed.py`

**Interfaces:**
- Consumes: `TextBox`, `best_match`
- Produces: `FeedLine(killer: str, target: str, y: float)`; `group_lines(boxes: list[TextBox]) -> list[FeedLine]`; `player_kill(line: FeedLine, names: list[str], tolerance: float, ignored: list[str]) -> float | None` (pontuação ou `None`); `DEFAULT_IGNORED = ["BOLSA DE ALMAS"]`

- [ ] **Step 1: Testes que falham**, com `box(text, x, y)` criando `TextBox` de altura 9 e largura 7 por letra

```python
def test_screenshot_layout():
    lines = group_lines([box("TOMILHO",32,165), box("SALSINHA",165,165), box("813",119,179),
                         box("CUMIN13",33,207), box("601",106,207), box("BOLSA DE ALMAS",130,208),
                         box("ALECRIM",35,242), box("MUSO",169,242), box("816",119,256)])
    assert [(l.killer, l.target) for l in lines] == [
        ("TOMILHO","SALSINHA"), ("CUMIN13","BOLSA DE ALMAS"), ("ALECRIM","MUSO")]

def test_kill_death_objective():
    k = lambda a, b, n: player_kill(FeedLine(a, b, 0), [n], 80, DEFAULT_IGNORED)
    assert k("ALECRIM", "MUSO", "alecrim") == 100
    assert k("MUSO", "ALECRIM", "ALECRIM") is None
    assert k("TOMILHO", "MUSO", "ALECRIM") is None
    assert k("CUMIN13", "BOLSA DE ALMAS", "CUMIN13") is None
    assert k("CUMIN13", "B0LSA DE ALMAS", "CUMIN13") is None

def test_split_nickname():
    l = group_lines([box("O",10,50), box("JOGADOR",20,50), box("MUSO",169,50)])
    assert (l[0].killer, l[0].target) == ("O JOGADOR", "MUSO")
```

- [ ] **Step 2:** Rodar, esperado FAIL.
- [ ] **Step 3:** Implementar: mesma linha quando os centros distam até 0,6 da altura mediana; unir caixas vizinhas com vão menor que 0,6 da altura; primeiro texto = autor, último = alvo; descartar textos só numéricos entre eles; linhas sem dois textos são ignoradas. Alvo ignorado quando a semelhança é de pelo menos 80.
- [ ] **Step 4:** Rodar, esperado PASS; commit `feat: kill feed classification`.

### Task 7: Duplicatas e confiança

**Files:** Create `src/hadec/tracker.py`, `tests/test_tracker.py`

**Interfaces:**
- Consumes: `Kill`, `similarity`, `STRONG`, `SAME_TARGET`
- Produces: `class Tracker` com `add(time: float, seen: list[tuple[str, str, float]]) -> None` (autor, alvo e pontuação de cada linha do quadro) e `kills() -> list[Kill]`, por horário

- [ ] **Step 1: Testes que falham**

```python
def run(*frames):
    t = Tracker()
    for time, seen in frames: t.add(time, seen)
    return t.kills()

def test_same_line_once():
    k = run((10, [("F","MUSO",100)]), (10.5, [("F","MLISO",95)]), (11, [("F","MUSO",100)]))
    assert len(k) == 1 and k[0].time == 10 and k[0].confirmed and k[0].target == "MUSO"

def test_one_frame_is_doubtful():
    assert not run((10, [("F","MUSO",100)]))[0].confirmed

def test_weak_match_is_doubtful():
    assert not run((10, [("F","MUSO",82)]), (10.5, [("F","MUSO",82)]))[0].confirmed

def test_similar_victims_same_frame():
    s = [("F","TINI",100), ("F","TINO",100)]
    assert len(run((10, s), (10.5, s))) == 2

def test_window():
    a = [("F","MUSO",100)]
    assert len(run((10, a), (19.9, a))) == 1
    assert len(run((10, a), (20.5, a))) == 2
```

- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar: janela contada da última vez que a linha foi vista; em cada quadro, cada linha casa com no máximo uma kill, pelas melhores semelhanças primeiro; alvo final = o mais frequente; pontuação = a maior. **Step 4:** Rodar, esperado PASS; commit `feat: kill tracking`.

### Task 8: Análise e resultado salvo

**Files:** Create `src/hadec/analyze.py`, `src/hadec/project.py`, `tests/test_analyze.py`, `tests/test_project.py`

**Interfaces:**
- Consumes: Tarefas 1 a 3 e 5 a 7
- Produces:
  - `Options(names: list[str], region: Region, start: float, end: float, fps: float, tolerance: float, ignored: list[str], decode: Literal["auto","gpu","cpu"])`
  - `Result(kills: list[Kill], completed: bool, warnings: list[str], common_names: list[str])`
  - `analyze(info, options, reader, progress: Callable[[float], None], cancelled: Callable[[], bool], crops=iter_crops) -> Result`
  - `save_project(path: Path, info, options, result) -> None`; `load_project(path: Path) -> tuple[VideoInfo, Options, Result]`

- [ ] **Step 1: Testes que falham**, com leitor e `crops` falsos:
  - `test_reuses_unchanged`: 3 quadros iguais → 1 chamada ao leitor e `frames == 3`
  - `test_cancel_keeps_kills`: cancelar após a primeira kill → `completed is False` e 1 kill
  - `test_decoder_error_keeps_kills`: `MediaError` no meio → 1 kill, `completed is False`, 1 aviso
  - `test_auto_falls_back`: `gpu_works` falso em `auto` → usa CPU e avisa; em `gpu` → `MediaError`, sem trocar sozinho
  - `test_common_names_when_empty`: sem kills → nomes da esquerda mais lidos, até 5
  - `test_project_roundtrip`: salvar e abrir devolve valores iguais; JSON com `"version": 1`
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. Com `gpu` e decodificador falho a interface perguntará antes de trocar (plano 2). **Step 4:** Rodar, esperado PASS; commit `feat: analysis pipeline`.

### Task 9: Cálculo dos cortes e nomes

**Files:** Create `src/hadec/cuts.py`, `tests/test_cuts.py`

**Interfaces:**
- Consumes: `Kill`
- Produces: `Cut(start: float, end: float, kills: tuple[Kill, ...])`; `plan_cuts(items: list[tuple[Kill, float, float]], duration: float, merge: bool) -> list[Cut]` (kill, antes, depois); `merge_cuts(cuts) -> list[Cut]`; `clip_name(player: str, index: int, cut: Cut) -> str`; `joined_name(player: str) -> str`; `free_path(path: Path) -> Path`

- [ ] **Step 1: Testes que falham**, com `K(t)` criando kill com alvo `MUSO`

```python
def spans(items, merge=True, d=100):
    return [(c.start, c.end, len(c.kills)) for c in plan_cuts(items, d, merge)]

def test_spans():
    assert spans([(K(20), 8, 4)]) == [(12, 24, 1)]
    assert spans([(K(3), 8, 4), (K(98), 8, 4)]) == [(0, 7, 1), (90, 100, 1)]
    assert spans([(K(20), 8, 4), (K(30), 8, 4)]) == [(12, 34, 2)]
    assert spans([(K(20), 8, 4), (K(32), 8, 4)]) == [(12, 36, 2)]   # encostam
    assert spans([(K(20), 8, 4), (K(30), 8, 4)], merge=False) == [(12, 24, 1), (22, 34, 1)]

def test_limits():
    with pytest.raises(ValueError): plan_cuts([(K(20), 61, 4)], 100, True)
    with pytest.raises(ValueError): plan_cuts([(K(20), -1, 4)], 100, True)

def test_file_names(tmp_path):
    assert clip_name("ALECRIM", 1, plan_cuts([(K(5452), 8, 4)], 9999, True)[0]) == "ALECRIM_01_01h30m52s_MUSO.mp4"
    assert clip_name("A/B?", 2, plan_cuts([(K(20),8,4),(K(21),8,4)], 99, True)[0]) == "A_B__02_00h00m20s_2kills.mp4"
    assert joined_name("ALECRIM") == "ALECRIM_todas.mp4"
    p = tmp_path / "a.mp4"; p.touch()
    assert free_path(p).name == "a (2).mp4"
```

- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar; horário do nome = primeira kill; nomes reservados do Windows ganham `_`. **Step 4:** Rodar, esperado PASS; commit `feat: cut planning`.

### Task 10: Exportação sem perda

**Files:** Create `src/hadec/export.py`, `tests/test_export.py`

**Interfaces:**
- Consumes: `VideoInfo`, `Cut`, `merge_cuts`, `keyframe_at_or_before`, `probe`, nomes da Tarefa 9
- Produces: `ExportReport(files: list[Path], failures: list[tuple[str, str]], warnings: list[str])`; `export(info, cuts, player: str, folder: Path, clips: bool, joined: bool, progress, cancelled) -> ExportReport`; `real_start(info, cut) -> float`

- [ ] **Step 1: Testes que falham**
  - `test_lossless`: hashes dos pacotes de vídeo do clipe formam uma sequência contínua dos pacotes da origem (FFprobe `-show_data_hash sha256`)
  - `test_covers_request`: corte 5,3 a 11 → começa em 4,0; duração de pelo menos 6,9 s; codec, resolução e FPS iguais
  - `test_source_untouched`: SHA-256 da origem não muda
  - `test_joined`: cortes 2–5 e 14–18 → um arquivo, duração igual à soma real com erro de até 0,2 s, decodificação sem erro
  - `test_joined_merges_after_keyframe`: cortes 2–5 e 5,5–8 → um único trecho de 2 a 8
  - `test_no_audio`: exporta sem falha
  - `test_odd_paths`: pasta `São Paulo d'Ávila`, clipes e vídeo único
  - `test_never_overwrites`: exportar duas vezes cria `(2)`
  - `test_one_failure_continues`: primeiro clipe falha → o segundo existe e há 1 falha
  - `test_low_disk_space`: espaço simulado insuficiente → `MediaError` antes de criar arquivos
  - `test_not_16_9_warns`: 640x480 → 1 aviso e exporta em 640x480
- [ ] **Step 2:** Rodar `pytest tests/test_export.py -v`. Esperado: FAIL.
- [ ] **Step 3:** Implementar: buscar em `quadro-chave + 0,01`, `-map 0:v:0 -map 0:a:0? -c copy -avoid_negative_ts make_zero`; gravar em temporário na pasta de saída e renomear só após conferir. Vídeo único: trechos temporários e demuxer `concat`, com apóstrofos escapados. Temporários são removidos sempre, inclusive ao cancelar.
- [ ] **Step 4:** Rodar de novo. Esperado: PASS. Commit `feat: lossless export`.

### Task 11: Linha de comando e aceitação

**Files:** Create `src/hadec/cli.py`, `tests/test_cli.py`; Modify `pyproject.toml`

**Interfaces:**
- Consumes: todas
- Produces: `main(argv: list[str] | None = None) -> int`; comandos `test-frame VIDEO --at S --region x,y,w,h --name N`, `analyze VIDEO --name N [--alias A] --region ... --project P [--decode auto|gpu|cpu]`, `export P --out PASTA [--before 8] [--after 4] [--no-merge] [--mode clips|joined|both] [--yes all|confirmed]`; `summary(player: str, kills: list[Kill], clips: int, completed: bool) -> str`

`export` mostra o resumo e pergunta o que cortar: `t` todas (inclui duvidosas), `c` só confirmadas (quando há dos dois tipos), `e` escolher por números separados por vírgula, `n` nenhuma. `--yes` responde sem perguntar. Resposta inválida repete a pergunta; entrada encerrada vale `n`.

Testes da pergunta: `summary("ALECRIM", 12 confirmadas + 2 duvidosas, 13, True) == "ALECRIM fez 14 kills: 12 confirmadas e 2 duvidosas (13 clipes)."`; uma kill usa o singular; `completed=False` acrescenta `" Contagem parcial."`; resposta `n` sai com 0 e não cria arquivos; `c` ignora duvidosas; `t` inclui; sem kills não pergunta e sai com 0.

- [ ] **Step 1: Testes que falham:** os da pergunta, acima; `analyze` sem `--name` sai com código 2; `export` para pasta inexistente sai com 1 e mensagem clara; ciclo com vídeo gerado, em que o killfeed desenhado mostra `ALECRIM` / `MUSO` de 10 a 14 s, produz exatamente 1 clipe que cobre 2 a 14 s.
- [ ] **Step 2:** Rodar, esperado FAIL. **Step 3:** Implementar. **Step 4:** Rodar `pytest -v`, esperado tudo PASS; commit `feat: command line`.
- [ ] **Step 5: Aceitação:** rodar no trecho real da Tarefa 4: pelo menos 95% das kills achadas e no máximo 5% de falsas entre as confirmadas. Medir CPU e GPU. Registrar em `docs/validation/` o resultado obtido, mesmo se ficar abaixo da meta. Os outros dois streamers exigidos pelo desenho ficam para antes da publicação (plano 3).
