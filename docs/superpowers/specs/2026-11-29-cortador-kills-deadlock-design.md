# HADEC - Deadlock vod cut: desenho

Data: 2026-11-29
Situação: aprovado pelo usuário em 2026-11-29

Legenda: **[você]** = decidido pelo usuário. **[proposta]** = escolha minha, aberta a correção.

## 1. Intenção

App de Windows que recebe uma VOD da Twitch em MP4 de uma partida de Deadlock, lê o killfeed, encontra as eliminações de um jogador informado pelo nickname e corta o vídeo apenas nesses momentos. **[você]**

O app é para uso público, será publicado no GitHub, terá instalador e será configurável pelo usuário. **[você]**

O destino dos cortes não foi informado. O desenho mantém o material original e não presume uma plataforma.

## 2. Objetivos

- Encontrar kills pelo nome do jogador no killfeed. **[você]**
- Nickname e segundos antes/depois da kill ajustáveis. **[você]**
- Leitura com RapidOCR e opção de GPU para decodificar o vídeo. **[você]**
- Saída 16:9 com a mesma qualidade, sem perdas, por cópia direta. **[você]**
- Tudo local e gratuito; o vídeo não sai do PC. **[proposta]**
- Vídeos cortados salvos em uma pasta escolhida previamente pelo usuário. **[você]**
- Instalação simples por quem não é técnico. **[proposta]**
- Revisão dos cortes antes de exportar. **[proposta]**

## 3. Fora do escopo

Baixar VODs, API do Deadlock, formato vertical, transições, legendas, música, mudança de resolução/FPS, outros jogos, detecção por som ou pelo ícone "MATOU", treino de modelo próprio.

## 4. O que seria um fracasso

- Cortar kills de aliados, assistências ou mortes do jogador como se fossem kills.
- Perder parte do intervalo que o usuário pediu.
- Reduzir a qualidade do vídeo.
- Travar ou usar memória demais em VODs de 9 horas ou 10 GB.
- Sobrescrever ou alterar o arquivo original.

## 5. Abordagens consideradas

| Abordagem | Compromisso | Resultado |
|---|---|---|
| **OCR no killfeed** | Funciona com qualquer VOD e sem internet; depende de ler o nome | **Escolhida [você]** |
| Killfeed + API da comunidade | Confere as kills; exige conta e sincronia, e pode faltar partida personalizada | Descartada |
| Só API | Não depende da imagem; mesmos problemas de disponibilidade e sincronia | Descartada |

**Corte:** cópia direta **[você]**. Descartados: corte inteligente (emendas frágeis) e recodificação sem perdas (arquivos muito maiores).

**Interface:** PySide6 **[proposta]**. Descartados: CustomTkinter (sem player), Flet (menos controle) e pywebview (risco com arquivos enormes).

## 6. Evidências

- Um print de 1325x739 com três linhas no killfeed foi lido com o OCR do Windows. Com ampliação de 3x, os três nomes da esquerda saíram certos; na direita, `MUSO` virou `MLISO`. Sem ampliar, houve erros.
- O RapidOCR **ainda não foi testado** e nenhum vídeo foi analisado.
- A linha "BOLSA DE ALMAS" tem formato parecido, mas não é kill.

## 7. Uso

### Tela principal

- **Vídeo:** arquivo MP4 e trecho a analisar (padrão: inteiro).
- **Saída:** pasta dos vídeos cortados.
- **Jogador:** nickname; outros nomes; tolerância; marcar área do killfeed; Testar.
- **Cortes:** segundos antes (padrão 8,0) e depois (padrão 4,0), de 0 a 60 em passos de 0,5; juntar kills próximas (ligado).
- **Processamento:** Automático, GPU ou CPU.
- **Analisar**, com progresso, tempo estimado e Cancelar. Cancelar mantém as kills já encontradas.

**Testar** mostra, em um instante escolhido, o recorte, o texto lido e como cada linha foi classificada.

### Resultado e pergunta

Ao terminar ou cancelar a análise, o app informa quantas kills o jogador fez e pergunta se é para cortar todas. **[você]** Exemplo: "ALECRIM fez 14 kills: 12 confirmadas e 2 duvidosas. Deseja cortar todas?" Respostas **[proposta]**:

- **Cortar todas (14):** exporta todas, inclusive as duvidosas, com os ajustes atuais.
- **Só confirmadas (12):** aparece apenas quando há duvidosas e confirmadas.
- **Escolher quais:** abre a tela de revisão.
- **Agora não:** guarda o resultado sem exportar.

Com a junção ligada, informa também quantos clipes serão gerados. Análise cancelada ou interrompida diz que a contagem é parcial. Sem kills, não pergunta; mostra o aviso da seção 10. Nada é exportado antes da resposta.

### Tela de revisão

Lista de kills com horário, jogador, vítima, confiança, antes/depois individuais e início real do corte; player para ver cada uma. Kills confiáveis vêm marcadas; duvidosas, desmarcadas. O usuário pode adicionar uma kill na posição do player. Mudar os segundos não repete a análise.

### Exportação

Clipes separados, vídeo único ou ambos. A pasta é escolhida antes da análise **[você]** e fica salva para as próximas vezes. Sem uma pasta válida e gravável, Analisar fica bloqueado. Todos os arquivos vão direto para ela; opcionalmente, o app cria uma subpasta por VOD (desligado). Ao terminar, há um botão para abrir a pasta. Nunca sobrescreve: se o nome existir, adiciona um número.

### Configurações

Uma tela própria reúne os padrões do usuário **[proposta]**: pasta de saída, subpasta por VOD, segundos antes/depois, juntar kills, tipo de saída, decodificação, quadros por segundo, tolerância, objetivos ignorados, padrão dos nomes de arquivo, perfis e idioma (português ou inglês). Há um botão para restaurar os padrões. Ficam em `%APPDATA%`, sobrevivem a atualizações e não exigem editar arquivos. Perfis podem ser exportados e importados.

## 8. Detecção

1. O FFmpeg decodifica o trecho, recorta a área do killfeed e entrega quadros com seus horários reais. Padrão: só quadros-chave quando o intervalo entre eles é de até 3 s; senão, 2 quadros por segundo. O vídeo é lido em fluxo, nunca carregado inteiro.
2. Quadros cujo recorte não mudou de forma relevante não passam por OCR; mantêm o resultado anterior.
3. O recorte é ampliado (inicialmente 3x) e lido pelo RapidOCR.
4. Os textos são agrupados em linhas pela altura; em cada linha, o texto da esquerda é o autor e o segundo texto com letras é o alvo. O killfeed escreve em maiúsculas: textos em minúsculas (balões de fala, itens da loja, nomes sobre personagens) são ignorados.
5. A linha é kill quando:
   - o autor corresponde ao nickname ou a outro nome, sem diferenciar maiúsculas e dentro da tolerância; e
   - o alvo existe e não está na lista de objetivos ignorados, que começa com "BOLSA DE ALMAS", "GUARDIÃO", "ANDADOR", "A FENDA FOI CAPTURADA!" e "DEVOLVEU!".
6. Jogador à direita é morte, portanto ignorada. Os retratos de assistência não têm texto com o nome e não contam.
7. **Duplicatas:** a linha é acompanhada entre quadros mesmo mudando de posição. O mesmo autor com um alvo parecido, visto há até 10 s, é a mesma kill. Alvos diferentes são kills diferentes.
8. **Confiança:** confirmada com dois ou mais quadros e correspondência forte. Um só quadro, alvo ilegível ou correspondência limítrofe resulta em duvidosa. A contagem de quadros inclui os que reaproveitaram o resultado.
9. O horário da kill é o primeiro quadro em que a linha apareceu.

A cor **não** elimina linhas na primeira versão, porque a placa inimiga varia (magenta em um vídeo, vermelha em outro).

Após a varredura, o horário de cada kill é refinado relendo só os segundos antes da primeira aparição.

A área do killfeed é marcada pelo usuário e guardada como proporção da imagem. Nickname, outros nomes, tolerância, área e segundos são salvos por perfil de streamer.

## 9. Cortes

- Intervalo: kill − antes até kill + depois, limitado ao início e fim do vídeo.
- **Juntar kills próximas:** intervalos que se sobrepõem ou encostam viram um só, cobrindo todos. Desligado, cada kill gera seu clipe. No vídeo único a junção ocorre sempre, para não repetir cenas.
- O início vai para o quadro-chave anterior ou igual ao pedido. O corte pode começar antes, nunca depois. O final pode variar alguns quadros.
- Se, após esse ajuste, dois cortes se sobrepuserem, o vídeo único os junta também.
- Vídeo e áudio são copiados para MP4. O vídeo único usa cortes secos.
- Após exportar, o app confere que o arquivo abre, tem vídeo e áudio quando a VOD tem, mantém codec, resolução e FPS e cobre o intervalo pedido.
- Se a VOD não for 16:9, avisa e mantém a proporção original.

Nomes: `ALECRIM_01_01h30m52s_MUSO.mp4`; com várias kills, `ALECRIM_02_01h34m10s_2kills.mp4`; vídeo único, `ALECRIM_todas.mp4`. Caracteres inválidos no Windows são trocados por `_`.

## 10. Erros

| Situação | Comportamento |
|---|---|
| GPU falha ou não é compatível | Automático usa CPU e avisa; em GPU, pergunta antes de trocar |
| Nenhuma kill encontrada | Sugere Testar e mostra os nomes mais lidos |
| Arquivo inválido ou com trecho corrompido | Mensagem clara; preserva o que já foi encontrado |
| Espaço em disco insuficiente | Avisa antes de exportar |
| Um clipe falha | Continua os demais e lista a falha |

## 11. Componentes

Python, PySide6, FFmpeg/FFprobe embutidos, RapidOCR com ONNX Runtime, OpenCV, NumPy, RapidFuzz e PyInstaller. **[proposta]** Automático usa a CPU, mais rápida na validação; a GPU é opcional e usada na decodificação por D3D11VA (AMD, NVIDIA e Intel); o OCR roda na CPU ou, por opção do usuário, localiza o texto na placa de vídeo por DirectML (`onnxruntime-directml`), com volta automática à CPU.

Partes separadas e testáveis sem interface: leitura do vídeo, OCR, classificação das linhas, acompanhamento das kills, cálculo dos cortes, exportação e perfis.

**Por que FFmpeg:** funciona com os três fabricantes de GPU, usa o decodificador de hardware delas, copia sem recodificar e é gratuito. Alternativas específicas, como PyNvVideoCodec, podem decodificar mais rápido, mas só em NVIDIA.

### Distribuição pública **[proposta, salvo GitHub e instalador]**

- **Instalador:** Inno Setup, por usuário e sem exigir administrador, com atalho, desinstalador e escolha de pasta. Inclui FFmpeg e os modelos do RapidOCR; funciona sem Python nem internet. A desinstalação pergunta se remove as configurações e nunca apaga vídeos.
- **Sistema:** Windows 10 (22H2) e 11, 64 bits.
- **Pacote:** PyInstaller em modo pasta, para que as bibliotecas LGPL possam ser substituídas.
- **Licenças:** MIT para o código do app; FFmpeg em compilação LGPL; avisos e textos de licença de todas as dependências, com indicação do código-fonte correspondente. As licenças dos modelos e do instalador devem ser conferidas antes do lançamento.
- **GitHub:** README em português e inglês com instalação e uso, LICENSE, notas de versão, modelo de relato de erro e o instalador em Releases com SHA-256. O instalador é gerado por GitHub Actions.
- **Assinatura:** sem certificado pago, o Windows pode mostrar o aviso do SmartScreen. O README explica isso e como conferir o SHA-256.
- **Privacidade:** sem telemetria, conta ou envio de vídeos. O app não verifica atualizações sozinho. VODs, prints de streamers e configurações pessoais não entram no repositório.
- **Nome:** HADEC - Deadlock vod cut **[você]**. Nomes derivados **[proposta]**: janela e instalador com o nome completo; atalho `HADEC`; programa `HADEC.exe`; instalador `HADEC-Setup-<versão>.exe`; repositório `hadec-deadlock-vod-cut`; configurações em `%APPDATA%\HADEC`.
- **Marca:** "Deadlock" aparece só para descrever o jogo atendido. Ícone próprio, sem arte do jogo, e aviso de que o app não é ligado à Valve. Antes de publicar, verificar se "HADEC" já é usado por outro software.
- Criar o repositório e publicar dependem de confirmação do usuário na hora.

A análise roda fora da linha principal da interface. O resultado é salvo, para reabrir sem analisar de novo.

## 12. Testes e aceitação

- Testes automáticos de nomes parecidos, kill/morte/objetivo, duplicatas, kills múltiplas, junção, limites e nomes de arquivo.
- Vídeo curto gerado para testar o ciclo análise → cortes → conferência.
- Cópia sem perdas: comparar os pacotes de vídeo do clipe com os correspondentes da VOD.
- **Teste real obrigatório:** um trecho de VOD com kills anotadas manualmente. Meta inicial **[proposta]**: achar pelo menos 95% e ter no máximo 5% de falsas entre as confirmadas.
- Medir CPU e GPU nesse trecho.
- Como o app é público, testar VODs de pelo menos três streamers, com HUDs e resoluções diferentes (720p e 1080p).
- Instalar, usar, atualizar e desinstalar em um Windows sem Python nem FFmpeg, com nomes de pasta contendo espaços e acentos.

O teste real depende de uma VOD fornecida pelo usuário. Sem ela, a precisão não pode ser considerada verificada.

## 13. Ordem e o que fica com quem constrói

Primeiro validar RapidOCR e o killfeed em uma VOD real; depois detecção, cortes, interface, configurações, instalador e publicação. Se a validação falhar, rever a abordagem antes de continuar.

Ficam com quem constrói: limiares de mudança e tolerância, ampliação exata, acabamento visual e formato do arquivo de resultados. Se 2 quadros por segundo perderem kills no teste real, aumentar.
