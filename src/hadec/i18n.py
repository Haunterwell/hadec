"""Textos do programa em português e inglês."""

from .models import Kill, Notice

# chave: (português, inglês)
_BOTH = {
    # problemas que impedem analisar
    "problem.no_video": ("Escolha um vídeo", "Choose a video"),
    "problem.no_nickname": ("Informe o nickname", "Enter the nickname"),
    "problem.no_region": ("Marque a área do killfeed", "Mark the kill feed area"),
    "problem.no_players": ("Coloque pelo menos um jogador", "Add at least one player"),
    "problem.duplicate_player": ("Há jogadores repetidos na lista", "The list has repeated players"),
    "problem.no_match_area": ("Marque o relógio da partida ou desligue Separar por partida",
                              "Mark the match clock or turn off Split by match"),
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
    "error.ocr_no_gpu": (
        "Nenhuma placa de vídeo foi mais rápida que a CPU; o texto foi lido na CPU",
        "No graphics card was faster than the CPU; the text was read on the CPU"),
    "error.ocr_gpu_broken": (
        "A placa de vídeo falhou durante a leitura; o resto do texto foi lido na CPU",
        "The graphics card failed while reading; the rest of the text was read on the CPU"),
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
    "summary.players": ("{list} ({clips}).", "{list} ({clips})."),
    # marcar área
    "common.cancel": ("Cancelar", "Cancel"),
    "region.time": ("Instante", "Moment"),
    "region.test": ("Testar", "Test"),
    "region.lines": ("Linhas do killfeed", "Kill feed lines"),
    "region.loading": ("Carregando o quadro…", "Loading the frame…"),
    "region.reading": ("Lendo…", "Reading…"),
    "region.nothing": ("Nenhuma linha do killfeed foi encontrada nesta área.",
                       "No kill feed line was found in this area."),
    "region.kill": ("kill do jogador", "player's kill"),
    "region.death": ("morte do jogador", "player's death"),
    "region.kill_of": ("kill de {player}", "kill by {player}"),
    "region.death_of": ("morte de {player}", "death of {player}"),
    "region.objective": ("objetivo ignorado", "ignored objective"),
    "region.other": ("outra linha", "other line"),
    "match.clock": ("Relógio (recomendado)", "Clock (recommended)"),
    "match.code": ("Código da partida", "Match code"),
    "match.code_hint": ("Use só se o relógio não aparecer. Costuma ser pequeno e pode ficar coberto "
                        "pela sobreposição da live.",
                        "Use only if the clock is not shown. It is usually small and may be covered "
                        "by the stream overlay."),
    "match.read": ("Lido: {value}", "Read: {value}"),
    "region.no_clock": ("Não li um relógio aqui.", "No clock read here."),
    "region.no_code": ("Não li um código aqui.", "No code read here."),
    "preview.empty": ("Arraste a VOD aqui", "Drop the VOD here"),
    "preview.change": ("Trocar vídeo…", "Change video…"),
    "preview.adjust": ("Ajustar:", "Adjust:"),
    "preview.killfeed": ("Killfeed", "Kill feed"),
    "preview.clock": ("Relógio", "Clock"),
    "preview.span_from": ("Analisar de", "Analyze from"),
    "preview.span_to": ("até", "to"),
    "preview.use": ("Usar sugestão", "Use suggestion"),
    "preview.use_hint": ("Aceita o retângulo tracejado como está.",
                         "Accepts the dashed rectangle as it is."),
    "preview.raw": ("Texto lido: {text}", "Text read: {text}"),
    "preview.hint": ("Arraste sobre o quadro para marcar a área escolhida. Use um instante em que "
                     "ela apareça e clique em Testar.",
                     "Drag over the frame to mark the chosen area. Pick a moment when it is "
                     "visible and click Test."),
    # tela principal
    "common.choose": ("Escolher…", "Choose…"),
    "common.yes": ("Sim", "Yes"),
    "common.no": ("Não", "No"),
    "menu.file": ("&Arquivo", "&File"),
    "menu.open_video": ("Abrir vídeo…", "Open video…"),
    "menu.quit": ("Sair", "Quit"),
    "mode.clips": ("Clipes separados", "Separate clips"),
    "mode.joined": ("Vídeo único", "Single video"),
    "mode.both": ("Clipes e vídeo único", "Clips and single video"),
    "ocr.cpu": ("CPU (padrão)", "CPU (default)"),
    "ocr.gpu": ("Placa de vídeo (GPU)", "Graphics card (GPU)"),
    "settings.ocr": ("Leitura do texto (OCR)", "Text reading (OCR)"),
    "settings.ocr_hint": (
        "A GPU pode ser bem mais rápida. Se ela falhar ou for mais lenta, o HADEC usa a CPU.",
        "The GPU can be much faster. If it fails or is slower, HADEC uses the CPU."),
    "main.videos": ("Vídeos", "Videos"),
    "main.player": ("Jogador", "Player"),
    "main.profile": ("Perfil", "Profile"),
    "main.no_profile": ("Sem perfil", "No profile"),
    "main.save_profile": ("Salvar perfil…", "Save profile…"),
    "main.profile_name": ("Nome do perfil:", "Profile name:"),
    "main.replace_profile": ("Substituir o perfil {name}?", "Replace the profile {name}?"),
    "main.nickname": ("Nickname", "Nickname"),
    "main.aliases": ("Outros nomes", "Other names"),
    "main.championship": ("Campeonato", "Championship"),
    "main.players": ("Jogadores", "Players"),
    "main.players_hint": ("Um jogador por linha; outros nomes depois de vírgula",
                          "One player per line; other names after a comma"),
    "main.aliases_hint": ("Opcional, separados por vírgula", "Optional, separated by commas"),
    "main.tolerance": ("Tolerância", "Tolerance"),
    "main.tolerance_hint": ("Semelhança mínima entre o texto lido e o nickname, de 50 a 100. "
                            "Valores menores aceitam mais erros de leitura.",
                            "Minimum similarity between the text read and the nickname, from 50 to "
                            "100. Lower values accept more reading errors."),
    "main.cuts": ("Cortes", "Cuts"),
    "main.before": ("Antes da kill", "Before the kill"),
    "main.after": ("Depois da kill", "After the kill"),
    "main.merge": ("Juntar kills próximas", "Merge nearby kills"),
    "main.split": ("Separar por partida", "Split by match"),
    "main.whole": ("Partida inteira", "Whole match"),
    "main.mode": ("Gerar", "Create"),
    "main.output": ("Pasta de saída", "Output folder"),
    "main.analyze": ("Analisar", "Analyze"),
    "main.cut": ("Cortar…", "Cut…"),
    "main.progress": ("Progresso da análise", "Analysis progress"),
    "main.starting": ("Iniciando…", "Starting…"),
    "main.cancelling": ("Cancelando…", "Cancelling…"),
    "main.remaining": ("Faltam {time}", "{time} left"),
    "main.close_running": ("Há uma análise em andamento. Cancelar e fechar?",
                           "An analysis is running. Cancel it and close?"),
    "main.not_saved": ("Não foi possível salvar: {detail}", "Could not save: {detail}"),
    "main.settings_restored": ("Parte do arquivo de configurações era inválida e foi trocada pelos "
                               "padrões. O arquivo antigo foi guardado como cópia.",
                               "Part of the settings file was invalid and was replaced by the "
                               "defaults. The old file was kept as a copy."),
    # pergunta e exportação
    "common.close": ("Fechar", "Close"),
    "file.one": ("{n} arquivo criado", "{n} file created"),
    "file.many": ("{n} arquivos criados", "{n} files created"),
    "failure.one": ("{n} falha.", "{n} failure."),
    "failure.many": ("{n} falhas.", "{n} failures."),
    "result.question": ("Deseja cortar todas?", "Cut all of them?"),
    "result.all": ("Cortar todas ({n})", "Cut all ({n})"),
    "result.confirmed": ("Só confirmadas ({n})", "Confirmed only ({n})"),
    "result.review": ("Escolher quais…", "Choose which…"),
    "result.later": ("Agora não", "Not now"),
    "result.none": ("Nenhuma kill encontrada. Confira o nickname e a área do killfeed com o botão "
                    "Testar.",
                    "No kills found. Check the nickname and the kill feed area with the Test button."),
    "result.common": ("Nomes mais lidos: {names}", "Most read names: {names}"),
    "export.title": ("Exportar", "Export"),
    "export.details": ("Detalhes", "Details"),
    "export.running": ("Exportando {clips} para {folder}", "Exporting {clips} to {folder}"),
    "export.done": ("{clips} em {folder}.", "{clips} in {folder}."),
    "export.splitting": ("Separando partidas…", "Splitting matches…"),
    "export.matches": ("{n} partidas.", "{n} matches."),
    "export.one_match": ("1 partida.", "1 match."),
    "error.no_matches": ("Não achei o relógio; os clipes ficaram direto na pasta.",
                         "No clock found; the clips were saved straight in the folder."),
    "export.cancelled": ("Exportação cancelada.", "Export cancelled."),
    "export.failed": ("Não foi possível exportar.", "Could not export."),
    "export.open_folder": ("Abrir pasta", "Open folder"),
    "export.choose_folder": ("A pasta de saída não está disponível. Escolha outra",
                             "The output folder is not available. Choose another"),
    "export.close_running": ("Há uma exportação em andamento. Cancelar e fechar?",
                             "An export is running. Cancel it and close?"),
    # revisão
    "menu.open_analysis": ("Abrir análise anterior…", "Open previous analysis…"),
    "main.analysis_files": ("Análises do HADEC", "HADEC analyses"),
    "main.find_video": ("A VOD desta análise não foi encontrada. Escolha onde ela está",
                        "The VOD of this analysis was not found. Choose where it is"),
    "review.player": ("Jogador", "Player"),
    "review.which_player": ("De qual jogador é a kill?", "Whose kill is it?"),
    "review.title": ("Escolher kills", "Choose kills"),
    "review.cut": ("Cortar", "Cut"),
    "review.time": ("Horário", "Time"),
    "review.who": ("Kill", "Kill"),
    "review.sure": ("Confiança", "Confidence"),
    "review.before": ("Antes", "Before"),
    "review.after": ("Depois", "After"),
    "review.real": ("Início real", "Real start"),
    "review.real_hint": ("O corte começa no quadro-chave anterior ao início pedido, para não perder "
                         "qualidade.",
                         "The cut starts at the keyframe before the requested start, so no quality is "
                         "lost."),
    "review.confirmed": ("Confirmada ({score}%)", "Confirmed ({score}%)"),
    "review.doubtful": ("Duvidosa ({score}%)", "Doubtful ({score}%)"),
    "review.manual": ("Adicionada à mão", "Added by hand"),
    "review.manual_who": ("Kill manual", "Manual kill"),
    "review.add": ("Adicionar kill aqui", "Add kill here"),
    "review.remove": ("Remover", "Remove"),
    "review.mark_all": ("Marcar todas", "Mark all"),
    "review.mark_none": ("Desmarcar todas", "Unmark all"),
    "review.export": ("Exportar marcadas", "Export marked"),
    "review.total": ("Marcadas: {kills}, {clips}", "Marked: {kills}, {clips}"),
    "review.no_play": ("Este vídeo não pôde ser reproduzido aqui. A lista e a exportação continuam "
                       "funcionando.",
                       "This video could not be played here. The list and the export still work."),
    "review.position": ("Posição no vídeo", "Position in the video"),
    "review.volume": ("Volume", "Volume"),
    "review.play": ("Reproduzir", "Play"),
    "review.pause": ("Pausar", "Pause"),
    # configurações
    "common.save": ("Salvar", "Save"),
    "menu.settings": ("&Configurações", "&Settings"),
    "menu.open_settings": ("Configurações…", "Settings…"),
    "settings.title": ("Configurações", "Settings"),
    "settings.general": ("Geral", "General"),
    "settings.analysis": ("Análise", "Analysis"),
    "settings.profiles": ("Perfis", "Profiles"),
    "settings.language": ("Idioma", "Language"),
    "settings.subfolder": ("Criar uma subpasta para cada VOD", "Create a subfolder for each VOD"),
    "settings.pattern": ("Nome dos arquivos", "File names"),
    "settings.pattern_hint": ("Campos: {jogador}, {n}, {tempo} e {vitima}. {n} é "
                              "obrigatório.",
                              "Fields: {jogador} (player), {n} (number), {tempo} (time) and "
                              "{vitima} (victim). {n} is required."),
    "settings.pattern_error": ("O nome precisa ter o campo n entre chaves e só usar os campos listados.",
                               "The name needs the field n in braces and may only use the listed "
                               "fields."),
    "settings.fps": ("Quadros por segundo", "Frames per second"),
    "settings.fps_hint": ("Usado só em vídeos com poucos quadros-chave. Valores maiores deixam a "
                          "análise mais lenta.",
                          "Only used in videos with few keyframes. Higher values make the analysis "
                          "slower."),
    "settings.ignored": ("Objetivos ignorados,\num por linha", "Ignored objectives,\none per line"),
    "settings.profiles_hint": ("O nickname, a área e os segundos de um perfil são ajustados na tela "
                               "principal, com Salvar perfil.",
                               "The nickname, area and seconds of a profile are set on the main "
                               "screen, with Save profile."),
    "settings.new": ("Novo…", "New…"),
    "settings.rename": ("Renomear…", "Rename…"),
    "settings.delete": ("Apagar…", "Delete…"),
    "settings.delete_ask": ("Apagar o perfil {name}?", "Delete the profile {name}?"),
    "settings.import": ("Importar…", "Import…"),
    "settings.export": ("Exportar…", "Export…"),
    "settings.restore": ("Restaurar padrões", "Restore defaults"),
    "settings.restore_ask": ("Restaurar todas as configurações para os padrões? Os perfis são mantidos.",
                             "Restore all settings to the defaults? Profiles are kept."),
    # proteção do trabalho feito
    "main.replace_edited": ("A análise atual tem ajustes feitos à mão. Analisar de novo e "
                            "substituí-los?",
                            "The current analysis has manual changes. Analyze again and replace them?"),
    "main.replace_partial": ("A nova análise não terminou e achou {new}. Substituir o resultado "
                             "anterior, com {old}?",
                             "The new analysis did not finish and found {new}. Replace the previous "
                             "result, with {old}?"),
    "result.add_by_hand": ("Deseja adicionar kills à mão?", "Add kills by hand?"),
    "main.settings_unreadable": ("O arquivo de configurações não pôde ser lido. O HADEC vai usar os "
                                 "padrões e não gravará mudanças nas configurações desta vez.",
                                 "The settings file could not be read. HADEC will use the defaults and "
                                 "will not save settings changes this time."),
    "main.already_open": ("O HADEC já está aberto.", "HADEC is already open."),
    "main.unexpected": ("Erro inesperado: {detail}\n\nOs detalhes estão em {file}",
                        "Unexpected error: {detail}\n\nDetails are in {file}"),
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


def players_summary(kills: list[Kill], clips: int, completed: bool,
                    language: str | None = None) -> str:
    """Campeonato: kills de cada jogador, de quem fez mais para quem fez menos."""
    counts: dict[str, int] = {}
    for k in kills:
        who = k.player or k.killer
        counts[who] = counts.get(who, 0) + 1
    order = sorted(counts.items(), key=lambda x: (-x[1], x[0].casefold()))
    parts = [f"{who} {plural(n, 'kill', language) if i == 0 else n}"
             for i, (who, n) in enumerate(order)]
    text = tr("summary.players", language, list=", ".join(parts),
              clips=plural(clips, "clip", language))
    return text if completed else f"{text} {tr('summary.partial', language)}"


def summary_text(player: str, kills: list[Kill], clips: int, completed: bool,
                 language: str | None = None) -> str:
    sure = sum(k.confirmed for k in kills)
    text = tr("summary", language, player=player, kills=plural(len(kills), "kill", language),
              confirmed=plural(sure, "confirmed", language),
              doubtful=plural(len(kills) - sure, "doubtful", language),
              clips=plural(clips, "clip", language))
    return text if completed else f"{text} {tr('summary.partial', language)}"
