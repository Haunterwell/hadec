# Aceitação da interface (2026-11-29)

VOD do usuário, 1080p90, trecho 43:00 a 60:00, pela janela (sem tela física, Qt offscreen).

| Verificação | Resultado |
|---|---|
| Kills | 4 de 4, todas confirmadas, 0 falsas |
| Clipes | 4 de 4 idênticos byte a byte aos do motor e aos da referência |
| Cancelar perto de 45% | parou em 0,2 s e manteve 1 kill, com aviso de contagem parcial |
| Kill manual e segundos trocados | exportados de novo sem repetir a análise, sem sobrescrever |
| Tempo da análise | 110 s para 17 min de vídeo |
| Maior pausa da interface durante a análise | 26 ms |
| Pico de memória | 403 MB |
| VOD original | intacta |
| Sobras (temporários, FFmpeg) | nenhuma |

Telas em português e inglês, a 100% e 150%: nenhum texto cortado (conferência automática de botões,
caixas e rótulos).

Não verificado: reprodução do vídeo numa tela física e em outros computadores.
