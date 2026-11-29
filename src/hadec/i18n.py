"""Textos do programa em português e inglês."""

from .models import Kill, Notice

# chave: (português, inglês)
_BOTH = {
    # problemas que impedem analisar
    "problem.no_video": ("Escolha um vídeo", "Choose a video"),
    "problem.no_nickname": ("Informe o nickname", "Enter the nickname"),
    "problem.no_region": ("Marque a área do killfeed", "Mark the kill feed area"),
    "problem.no_output": ("Escolha uma pasta de saída que exista", "Choose an existing output folder"),
    "problem.output_not_writable": ("Não é possível gravar na pasta de saída",
                                    "The output folder is not writable"),
    "problem.bad_range": ("O trecho escolhido é inválido", "The selected range is invalid"),
    # erros e avisos
    "error.error": ("Ocorreu um erro", "Something went wrong"),
    "error.tool_missing": ("{name} não foi encontrado. Reinstale o HADEC.",
                           "{name} was not found. Reinstall HADEC."),
    "error.unreadable": ("Não foi possível ler {name}", "Could not read {name}"),
    "error.not_video": ("{name} não é um vídeo válido", "{name} is not a valid video"),
    "error.decode_failed": ("Falha ao decodificar {name}", "Could not decode {name}"),
    "error.damaged": ("Parte de {name} está corrompida e não pôde ser lida",
                      "Part of {name} is damaged and could not be read"),
    "error.truncated": ("{name} terminou antes do esperado; o arquivo pode estar incompleto",
                        "{name} ended early; the file may be incomplete"),
    "error.gpu_failed": ("A GPU não conseguiu decodificar este vídeo",
                         "The GPU could not decode this video"),
    "error.no_folder": ("A pasta de saída não existe: {folder}",
                        "The output folder does not exist: {folder}"),
    "error.disk_space": ("Espaço em disco insuficiente na pasta de saída",
                         "Not enough disk space in the output folder"),
    "error.no_permission": ("Sem permissão para gravar em {folder}",
                            "No permission to write to {folder}"),
    "error.bad_project": ("{name} não é um arquivo válido do HADEC", "{name} is not a valid HADEC file"),
    "error.project_target": ("A análise não pode ser salva por cima do vídeo",
                             "The analysis cannot be saved over the video"),
    "error.output_mismatch": ("O clipe gerado não passou na conferência",
                              "The generated clip failed verification"),
    "error.internal": ("Erro inesperado: {detail}", "Unexpected error: {detail}"),
    "error.not_16_9": ("O vídeo é {size}, não 16:9; a proporção original foi mantida",
                       "The video is {size}, not 16:9; the original aspect ratio was kept"),
    "error.wrong_video": ("{name} não parece ser a mesma VOD", "{name} does not look like the same VOD"),
    # resumo
    "kill.one": ("{n} kill", "{n} kill"),
    "kill.many": ("{n} kills", "{n} kills"),
    "confirmed.one": ("{n} confirmada", "{n} confirmed"),
    "confirmed.many": ("{n} confirmadas", "{n} confirmed"),
    "doubtful.one": ("{n} duvidosa", "{n} doubtful"),
    "doubtful.many": ("{n} duvidosas", "{n} doubtful"),
    "clip.one": ("{n} clipe", "{n} clip"),
    "clip.many": ("{n} clipes", "{n} clips"),
    "summary": ("{player} fez {kills}: {confirmed} e {doubtful} ({clips}).",
                "{player} got {kills}: {confirmed} and {doubtful} ({clips})."),
    "summary.partial": ("Contagem parcial.", "Partial count."),
    # marcar área
    "common.cancel": ("Cancelar", "Cancel"),
    "region.title": ("Área do killfeed", "Kill feed area"),
    "region.hint": ("Arraste um retângulo sobre o killfeed. Escolha um instante em que ele apareça e "
                    "clique em Testar.",
                    "Drag a rectangle over the kill feed. Pick a moment when it is visible and click "
                    "Test."),
    "region.time": ("Instante", "Moment"),
    "region.test": ("Testar", "Test"),
    "region.use": ("Usar esta área", "Use this area"),
    "region.read": ("Texto lido", "Text read"),
    "region.lines": ("Linhas do killfeed", "Kill feed lines"),
    "region.loading": ("Carregando o quadro…", "Loading the frame…"),
    "region.reading": ("Lendo…", "Reading…"),
    "region.nothing": ("Nenhuma linha do killfeed foi encontrada nesta área.",
                       "No kill feed line was found in this area."),
    "region.kill": ("kill do jogador", "player's kill"),
    "region.death": ("morte do jogador", "player's death"),
    "region.objective": ("objetivo ignorado", "ignored objective"),
    "region.other": ("outra linha", "other line"),
}

TEXTS = {"pt": {k: v[0] for k, v in _BOTH.items()}, "en": {k: v[1] for k, v in _BOTH.items()}}
_language = "pt"


def set_language(language: str) -> None:
    global _language
    if language not in TEXTS:
        raise ValueError(language)
    _language = language


def tr(key: str, language: str | None = None, **params) -> str:
    text = TEXTS[language or _language][key]
    return text.format(**params) if params else text


def plural(n: int, key: str, language: str | None = None) -> str:
    return tr(f"{key}.one" if n == 1 else f"{key}.many", language, n=n)


def notice(n: Notice) -> str:
    try:
        return tr(f"error.{n.code}", **n.params) if n.params else tr(f"error.{n.code}").format()
    except (KeyError, IndexError, ValueError):
        return n.message


def summary_text(player: str, kills: list[Kill], clips: int, completed: bool,
                 language: str | None = None) -> str:
    sure = sum(k.confirmed for k in kills)
    text = tr("summary", language, player=player, kills=plural(len(kills), "kill", language),
              confirmed=plural(sure, "confirmed", language),
              doubtful=plural(len(kills) - sure, "doubtful", language),
              clips=plural(clips, "clip", language))
    return text if completed else f"{text} {tr('summary.partial', language)}"
