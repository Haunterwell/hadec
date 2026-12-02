"""Transforma textos lidos em linhas do killfeed."""

from dataclasses import dataclass
from statistics import median

from .models import TextBox
from .names import best_match

# estruturas e eventos que aparecem no lugar da vítima
ADDED_IGNORED = ["GUARDIÕES DA BASE", "SANTUÁRIO", "CHEFE DO MEIO", "PATRONO", "REVIVEU!"]
DEFAULT_IGNORED = ["BOLSA DE ALMAS", "GUARDIÃO", "ANDADOR", "A FENDA FOI CAPTURADA!", "DEVOLVEU!",
                   *ADDED_IGNORED]
_OBJECTIVE = 80.0
# letras de mesma forma nas duas caixas: o OCR pode devolver "vox" para "VOX"
_SAME_SHAPE = set("ckopsuvwxz")


@dataclass(frozen=True)
class FeedLine:
    killer: str
    target: str
    y: float


def _has_letters(text: str) -> bool:
    return any(c.isalpha() for c in text)


def _looks_like_feed(text: str) -> bool:
    """O killfeed escreve em maiúsculas; alfabetos sem caixa são aceitos."""
    cased = [c for c in text
             if (c.isupper() or c.islower()) and c.casefold() not in _SAME_SHAPE]
    return not cased or sum(c.isupper() for c in cased) / len(cased) >= 0.6


def _rows(boxes: list[TextBox]) -> list[list[TextBox]]:
    limit = 0.6 * median(b.h for b in boxes)
    rows: list[list[TextBox]] = []
    for b in sorted(boxes, key=lambda b: b.y + b.h / 2):
        centre = b.y + b.h / 2
        if rows and abs(centre - (rows[-1][0].y + rows[-1][0].h / 2)) <= limit:
            rows[-1].append(b)
        else:
            rows.append([b])
    return [sorted(r, key=lambda b: b.x) for r in rows]


def _merge(row: list[TextBox]) -> list[str]:
    texts: list[str] = []
    end = None
    for b in row:
        if end is not None and b.x - end < 0.6 * b.h:
            texts[-1] += f" {b.text}"
        else:
            texts.append(b.text)
        end = b.x + b.w
    return texts


def group_lines(boxes: list[TextBox]) -> list[FeedLine]:
    boxes = [b for b in boxes if b.text.strip() and _looks_like_feed(b.text)]
    if not boxes:
        return []
    lines = []
    for row in _rows(boxes):
        names = [b for b in row if _has_letters(b.text)]
        if len(names) == 1 and row[0] is not names[0]:
            names.insert(0, row[0])  # nickname só com números
        elif len(names) == 1 and len(row) > 1:
            names.append(row[1])  # alvo ilegível ou só com números
        texts = _merge(names)
        if len(texts) >= 2:
            lines.append(FeedLine(texts[0], texts[1], row[0].y))
    return lines


def player_kill(line: FeedLine, names: list[str], tolerance: float,
                ignored: list[str]) -> float | None:
    score = best_match(line.killer, names)
    if score < tolerance or best_match(line.target, ignored) >= _OBJECTIVE:
        return None
    return score


def which_player(line: FeedLine, players: list[list[str]], tolerance: float,
                 ignored: list[str]) -> tuple[int, float] | None:
    """O jogador cujo nome mais se parece com o de quem matou; no empate, o primeiro."""
    best: tuple[int, float] | None = None
    for i, names in enumerate(players):
        score = player_kill(line, names, tolerance, ignored)
        if score is not None and (best is None or score > best[1]):
            best = (i, score)
    return best


def classify_player(line: FeedLine, players: list[list[str]], tolerance: float,
                    ignored: list[str]) -> tuple[str, int | None]:
    """Campeonato: como `classify`, dizendo também de qual jogador é a kill ou a morte."""
    who = which_player(line, players, tolerance, ignored)
    if who is not None:
        return "kill", who[0]
    if best_match(line.target, ignored) >= _OBJECTIVE:
        return "objective", None
    scores = [best_match(line.target, names) for names in players]
    if scores and max(scores) >= tolerance:
        return "death", scores.index(max(scores))
    return "other", None


def classify(line: FeedLine, names: list[str], tolerance: float, ignored: list[str]) -> str:
    """Como a linha é entendida: kill, death, objective ou other."""
    if player_kill(line, names, tolerance, ignored) is not None:
        return "kill"
    if best_match(line.target, ignored) >= _OBJECTIVE:
        return "objective"
    return "death" if best_match(line.target, names) >= tolerance else "other"
