# Validação do killfeed em VOD real

Data: 2026-11-29. Trecho de 17 min (43:00 a 60:00), 1080p a 90 FPS, H.264, interface em português.
PC: Ryzen 5 7500X3D, Radeon RX 9060 XT. Sem nicknames nem imagens, por privacidade.

**Estado:** aguardando a conferência do usuário. Não houve lista prévia de kills; a meta de 95% ainda não está comprovada de forma independente.

## Leitura do nickname
- 4 kills candidatas (49:52, 57:16, 57:34, 58:57), todas vistas em um quadro conferido visualmente.
- 7 mortes do jogador, com o nome à direita: nenhuma seria kill.
- 2 "BOLSA DE ALMAS" do jogador: nenhuma seria kill.
- 234 leituras do nickname: 231 exatas e 3 com erro, as 3 à direita (mortes) e em um só quadro da linha.

## Killfeed
- Cada linha fica cerca de 9 s na tela.
- Autor sempre em x≈48; alvo entre x≈160 e 240. Nome inimigo em placa vermelha (magenta em outro print), aliado em placa clara: a cor varia e não deve decidir.
- Objetivos na mesma posição do alvo: BOLSA DE ALMAS, GUARDIÃO, ANDADOR, A FENDA FOI CAPTURADA!, DEVOLVEU!. Há também linha só com ícone, sem alvo.
- Balões de fala (x>300) entram na área e apareceriam como "último texto".
- Loja e placar cobrem parte do killfeed e geram alvos falsos de um quadro.
- Não medido: "MATOU" em kill e assistência; tempo a 4 quadros/s (a linha dura 9 s).

## Velocidade
- Filtro de mudança quase inútil: 1886 de 2040 quadros foram lidos (92%).
- OCR: 0,173 s por leitura; total 340,7 s para 17 min (3,0x o tempo real), com a decodificação por GPU.
- Decodificar 300 s (duas medições): CPU 11,0 e 10,9 s; GPU 19,7 e 19,6 s; só quadros-chave na CPU 1,9 e 1,9 s.
- Quadros-chave a cada 2 s. Contando só leituras em múltiplos de 2 s, que nesta VOD ficam a até 16 ms dos quadros-chave, cada kill teria de 4 a 5 leituras. É simulação a partir da leitura a 2 quadros/s.

## Mudanças propostas
1. Ler só quadros-chave por padrão, se o intervalo for de até 3 s; senão 2 quadros/s.
2. Refinar o horário de cada kill lendo só os segundos antes da primeira aparição.
3. Alvo = segundo texto com letras, não o último; limitar a área à largura das placas.
4. Ampliar a lista de objetivos ignorados com os textos acima.
5. Automático = CPU; a GPU segue opcional.

## Aceitação do motor (Tarefa 11)
O usuário confirmou que o trecho tem 4 kills.
- Resultado: 4 de 4 achadas, todas confirmadas, 0 falsas. Amostra pequena: não comprova a meta de 95% em geral. Faltam as VODs de outros streamers.
- Análise de 17 min por quadros-chave: CPU 92,8 s (11,0x o tempo real); GPU 92,4 s (11,0x).
- Exportação de 4 clipes e 1 vídeo único: 6,4 s. Os pacotes de vídeo dos 4 clipes são idênticos aos da VOD; resolução, codec e FPS mantidos; todos decodificam sem erro.
- Cada clipe começou de 0,3 a 1,8 s antes do pedido, no quadro-chave anterior.

Depois das correções da revisão final: mesmas 4 kills e clipes idênticos byte a byte aos anteriores; CPU 92,7 s, GPU 93,0 s; 113 testes passam.
