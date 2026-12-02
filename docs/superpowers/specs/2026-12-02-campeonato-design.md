# Modo Campeonato: desenho

Data: 2026-12-02
Situação: aguardando aprovação do usuário

Legenda: **[você]** = decidido pelo usuário. **[proposta]** = escolha minha, aberta a correção.

## 1. Intenção

Criadores de conteúdo usam o HADEC para montar vídeos de **melhores momentos de um campeonato**. **[você]** Numa VOD de campeonato, interessam as kills de vários jogadores, não de um só, e os lances fortes de cada um, principalmente as multikills. Por isso, kills seguidas do mesmo jogador viram um clipe só. **[você]**

## 2. Objetivos

- Uma chave nova, **Campeonato**. Ligada, ela esconde o campo de nickname único e mostra um campo para a lista de jogadores a procurar. **[você]**
- A VOD é analisada como hoje, uma vez só, procurando kills de todos os jogadores da lista. **[você: abordagem 1]**
- Kills do **mesmo** jogador a até **30 s** uma da outra viram um clipe só. **[você]**
- Saída com **uma pasta por jogador**. **[você: opção A]**
- Pergunta do fim, revisão e Testar mostram de quem é cada kill. **[proposta, aprovada na conversa]**
- A lista de jogadores fica salva no perfil, para reaproveitar em outro dia do campeonato. **[proposta, aprovada na conversa]**

## 3. Fora do escopo

Descobrir os jogadores sozinho, separar por time, tolerância diferente por jogador, escolher os "melhores" lances automaticamente, aplicar a lista depois da análise (abordagem 3, recusada).

## 4. O que seria um fracasso

- A análise ficar sensivelmente mais lenta que hoje com uma lista de 10 a 12 jogadores.
- Uma kill contada para dois jogadores, ou kills de jogadores diferentes juntadas no mesmo clipe.
- O modo normal (um jogador) mudar de comportamento, de nome de arquivo ou de formato salvo de um jeito que quebre perfis e análises antigas.
- Nicks reais no repositório (testes, imagens, docs usam nomes inventados).

## 5. Abordagens consideradas

1. **Uma análise só, com a lista de jogadores.** Cada linha do killfeed é comparada com todos os nicks e vai para o mais parecido; cada kill guarda quem a fez. Mesma velocidade de hoje. Esquecer um jogador exige analisar de novo. **Escolhida [você]**
2. **Uma análise por jogador**, reaproveitando o modo atual. Lê a VOD N vezes; com 10 jogadores, inviável.
3. **Ler as kills de todo mundo e filtrar depois.** Permite acrescentar jogador sem reanalisar, mas o ajuste fino roda em todas as kills do campeonato (centenas) e guarda mais lixo de leitura.

## 6. Como fica

### 6.1 Tela principal **[proposta, aprovada]**

```
CORTES
  ◉ Campeonato
JOGADORES  (um por linha; outros nomes depois de vírgula)
  ┌──────────────────────────┐
  │ ALECRIM, ALECR1M         │
  │ MUSO                     │
  │ PAPAIA                   │
  └──────────────────────────┘
```

- A chave **Campeonato** fica no bloco Cortes, junto das outras chaves.
- Ligada: os campos **Nickname** e **Outros nomes** somem e aparece **Jogadores** (texto de várias linhas) no bloco Jogador. **Tolerância** continua e vale para todos. O primeiro nome de cada linha é o nome do jogador (pasta e arquivos); os outros, depois de vírgula, são outros jogos de letras do mesmo jogador.
- Ligada: **Juntar kills próximas** fica desligada e desabilitada (a regra do Campeonato a substitui); ao desligar o Campeonato, volta ao valor de antes.
- Problemas que impedem analisar, no rodapé: lista vazia ("Coloque pelo menos um jogador") e o mesmo nome em dois jogadores ("ALECRIM aparece em mais de um jogador").
- **Testar** na prévia mostra "ALECRIM → MUSO: kill de ALECRIM"; se o alvo é da lista, "MUSO → ALECRIM: morte de ALECRIM".

### 6.2 Análise **[você: abordagem 1; detalhes propostos]**

- Cada linha lida é comparada com os nomes de cada jogador. Vale o jogador cuja melhor semelhança é a maior, se passar da tolerância. Empate exato: fica com o primeiro da lista. Uma kill nunca vai para dois jogadores.
- Cada kill guarda o jogador (o primeiro nome da linha dele).
- O acompanhamento de uma kill entre quadros e o ajuste fino do momento separam por jogador: a mesma vítima morta por dois jogadores diferentes são duas kills.
- O modo normal é o caso de um jogador só, com o mesmo resultado de hoje.

### 6.3 Cortes **[você: 30 s, mesmo jogador]**

- Só entram as kills marcadas para cortar. Elas são separadas por jogador e ordenadas pelo tempo.
- Kills seguidas do mesmo jogador com até 30 s entre uma e a próxima (horário da kill) formam um grupo; o clipe vai do "antes" da primeira ao "depois" da última. Uma sequência de várias kills em que cada uma está a até 30 s da anterior forma um grupo só.
- Grupos de jogadores diferentes nunca se juntam, mesmo que os clipes se sobreponham.
- O nome do clipe usa o padrão atual com `{jogador}` = o jogador do grupo e `{vitima}` = "3kills" quando há mais de uma, como já é hoje. A numeração `{n}` recomeça em cada jogador.

### 6.4 Saída **[você: uma pasta por jogador]**

```
Clipes/
  ALECRIM/  ALECRIM_01_00h12m03s_3kills.mp4, ALECRIM_02_…
  MUSO/     MUSO_01_00h14m40s_PEDRA.mp4
```

- Com **Separar por partida**: `Partida 1 - 02-12-2026/ALECRIM/…`. A partida inteira (`Partida 1 - completa.mp4`) continua uma só, na pasta da partida.
- **Gerar → vídeo único** faz um vídeo por jogador (`ALECRIM/ALECRIM_todas.mp4`).
- A subpasta com o nome da VOD (opção das Configurações) continua valendo por fora.
- Jogador sem nenhuma kill marcada não ganha pasta.

### 6.5 Resultado e revisão **[proposta, aprovada]**

- Pergunta do fim: contagem por jogador, por exemplo "ALECRIM 7 kills, MUSO 4, PAPAIA 2", seguida do total de clipes.
- Revisão: coluna **Jogador**. **Adicionar kill aqui** pergunta (numa lista) de qual jogador é a kill. **[proposta]**

### 6.6 O que é salvo **[proposta]**

- Perfil e "última sessão": chave do Campeonato e a lista de jogadores. Perfis antigos abrem com o Campeonato desligado.
- Análise salva: a lista de jogadores e o jogador de cada kill. Análises antigas abrem como modo normal, com todas as kills do jogador de antes.

### 6.7 Linha de comando **[proposta]**

`--jogador "ALECRIM,ALECR1M"` repetível no lugar de `--name`, para analisar em modo Campeonato; na exportação, os cortes por jogador e as pastas seguem o que está salvo na análise.

### 6.8 Decisões de detalhe **[proposta]**

- **Agrupamento:** kills do mesmo jogador a até 30 s se juntam mesmo que os clipes não se encostem (o trecho entre elas entra no clipe). Dois clipes do mesmo jogador que se sobrepõem, mesmo com mais de 30 s entre as kills (antes/depois longos), também se juntam, para não repetir imagem. Jogadores diferentes nunca.
- **Com partidas:** primeiro as kills são separadas por partida, depois agrupadas por jogador dentro de cada partida. Um grupo nunca atravessa duas partidas. A numeração `{n}` recomeça em cada pasta de jogador.
- **Kills desmarcadas** saem antes do agrupamento e não quebram a sequência.
- **Vídeo único:** junta os clipes daquele jogador, na pasta dele, com o nome traduzido de hoje (`ALECRIM_todas.mp4`). "Os dois" põe clipes e vídeo único na pasta do jogador.
- **Quem conta:** só o lado de quem mata é comparado com a lista. O alvo só serve para o texto "morte de …" no Testar. Os objetivos ignorados valem como hoje. Os "nomes mais lidos" (quando nada é achado) continuam iguais.
- **Acompanhamento entre quadros e ajuste fino:** separados pelo jogador atribuído. Uma linha cujo matador não se parece com nenhum jogador é descartada.
- **Validação da lista:** nomes iguais sem diferença de maiúsculas e acentos, ou dois jogadores que dariam a mesma pasta, impedem analisar. Nomes só parecidos são permitidos: a kill vai para o mais parecido.
- **Compatibilidade:** o jogador da kill é opcional no arquivo; sem ele, vale o jogador da análise. Na linha de comando, `--jogador` junto com `--name` é erro.
- **Depois da análise:** exportação, revisão e "Adicionar kill aqui" usam a lista salva na análise. A lista da tela vale só para a próxima análise.

## 7. Testes **[proposta]**

Gerados com vídeo sintético e nomes inventados: atribuição ao jogador mais parecido e empate; duas kills na mesma vítima por jogadores diferentes; agrupamento de 30 s (29 s junta, 31 s separa, cadeia de três, jogadores diferentes colados não juntam); pastas por jogador com e sem partidas; vídeo único por jogador; perfil e análise antigos abrem; modo normal sem mudança de nomes e cortes.

## 8. Deixado para quem implementar

Nomes internos, onde a lista de jogadores mora nos tipos (`Options`, `Kill`), forma exata dos textos, desde que o comportamento acima e a compatibilidade com o que já está salvo sejam respeitados.
