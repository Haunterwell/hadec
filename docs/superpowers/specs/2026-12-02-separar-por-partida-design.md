# Separar por partida: desenho

Data: 2026-12-02
Situação: aguardando aprovação do usuário

Legenda: **[você]** = decidido pelo usuário. **[proposta]** = escolha minha, aberta a correção.

## 1. Intenção

Uma VOD costuma ter várias partidas. Hoje todos os clipes saem na mesma pasta, numerados em sequência. A opção nova separa os clipes por partida, cada uma em uma subpasta, e permite cortar uma partida inteira. **[você]**

## 2. Objetivos

- Opção **Separar por partida**, desligada por padrão. **[você]**
- Ao ligar, o usuário marca a área do **relógio** ou do **código da partida**. As duas opções existem, e o texto sempre diz que o relógio é melhor. **[você]**
- Uma subpasta por partida, dentro da pasta de saída, com o nome `Partida N - DD-MM-AAAA`. **[você]**
- A data é a do dia em que os cortes são feitos. **[você]**
- Opção para cortar a partida inteira. **[você]**
- Funcionar também em análises já salvas, sem analisar de novo. **[proposta]**

## 3. Fora do escopo

Achar partidas sem nenhuma kill do jogador, ler placar ou resultado da partida, buscar a data da live na Twitch, separar por outra coisa que não a partida.

## 4. O que seria um fracasso

- Juntar duas partidas na mesma pasta ou dividir uma partida em duas.
- Cortar a partida inteira faltando o começo ou o fim do jogo.
- Perder uma kill porque o relógio não foi lido nela.
- Deixar a análise normal mais lenta para quem não usa a opção.
- Alterar o vídeo original ou substituir arquivos que já existem.

## 5. Abordagens consideradas

1. **Ler a área só nos momentos das kills e depois procurar as bordas de cada partida.** Agrupa as kills pela leitura e, para cada grupo, procura onde a área aparece e some. Custa algumas dezenas de leituras por partida e funciona em análises salvas. Não encontra partidas sem kills. **Escolhida [você]**
2. **Ler a área durante toda a análise.** Acha todas as partidas, mas deixa a análise mais lenta e exige analisar de novo as VODs já analisadas.
3. **Detectar o relógio pela imagem, sem ler o texto.** Rápida, mas frágil com sobreposições da live e modo espectador. Descartada.

## 6. Como funciona

### 6.1 Leitura da área **[proposta]**

- Um quadro é tirado no instante pedido (`grab_frame`), recortado na área marcada e lido pelo mesmo leitor de OCR da análise (CPU ou GPU, conforme a configuração).
- **Relógio:** aceita `M:SS`, `MM:SS` e `H:MM:SS`. Corrige confusões comuns do OCR (`O`→`0`, `l`/`I`→`1`, `.`→`:`). O que não vira um tempo válido conta como "sem relógio".
- **Código da partida:** usa a sequência mais longa de algarismos lida na área, com pelo menos 6 dígitos. Dois códigos são a mesma partida se forem iguais ou se diferirem em no máximo um algarismo (erro de leitura).

### 6.2 Agrupar as kills **[proposta]**

- Cada kill marcada para cortar, inclusive as adicionadas à mão, tem a área lida no instante da kill. Se a leitura falhar, tenta mais 2 vezes, 1 segundo depois e 1 segundo antes.
- **Relógio:** o início estimado da partida é `instante da kill − tempo do relógio`. Kills em ordem de tempo ficam na mesma partida enquanto o início estimado não mudar mais que 5 minutos. A margem absorve pausas, e duas partidas reais começam bem mais longe uma da outra.
- **Código:** kills com o mesmo código ficam na mesma partida.
- **Kill sem leitura:** fica na partida cujo intervalo (6.3) contém o instante. Se nenhum contiver, fica na partida anterior mais próxima e, se não houver, na seguinte.
- Partidas são numeradas pela ordem na VOD, começando em 1, e só contam as que têm kills a cortar.

### 6.3 Bordas de cada partida **[proposta]**

Necessárias para a partida inteira e para encaixar kills sem leitura.

- **Início:** a partir da primeira kill do grupo, volta no vídeo até a área deixar de mostrar a mesma partida (relógio sumiu ou voltou a ser maior; código sumiu ou mudou). Com o relógio, começa a busca no início estimado, o que poupa leituras.
- **Fim:** a partir da última kill, avança até a área deixar de mostrar a mesma partida.
- Passos de 30 segundos e depois busca binária até 1 segundo de precisão. Uma borda só vale com 2 leituras seguidas sem a partida, para que uma leitura ruim não corte a partida ao meio.
- A busca pode sair do trecho analisado, mas não do vídeo nem do intervalo das partidas vizinhas.

### 6.4 Saída **[proposta, exceto o nome da pasta]**

```
Pasta de saída/
  (subpasta da VOD, se essa configuração já estiver ligada)/
    Partida 1 - 02-12-2026/
      NICK_01_00h43m12s_VITIMA.mp4
      NICK_02_00h47m30s_3kills.mp4
      NICK_todas.mp4                 (se vídeo único estiver ligado)
      Partida 1 - completa.mp4       (se partida inteira estiver ligada)
    Partida 2 - 02-12-2026/
      ...
```

- O nome da pasta é `Partida N - DD-MM-AAAA` em português e `Match N - YYYY-MM-DD` em inglês, conforme o idioma do app, com a data local do dia da exportação.
- Se a pasta já existir, usa `Partida 1 - 02-12-2026 (2)`, como já é feito com os arquivos.
- A numeração dos clipes recomeça em 01 em cada partida.
- **Juntar kills próximas** só junta kills da mesma partida.
- **Vídeo único:** um por partida, dentro da pasta dela.
- **Partida inteira:** do início ao fim encontrados em 6.3, com os segundos "antes" e "depois" configurados como margem, para pegar a contagem inicial e a tela de vitória. Usa o mesmo corte sem perda dos clipes, começando no quadro-chave anterior.
- **Se nenhuma partida for encontrada:** tudo sai direto na pasta, como hoje, com um aviso dizendo que a área não foi lida.
- O espaço livre em disco é conferido antes, incluindo as partidas inteiras.

### 6.5 Tela **[proposta]**

- No grupo de cortes: caixa **Separar por partida** e, ao lado, botão **Marcar relógio…**. A caixa **Partida inteira** aparece junto das opções de **Gerar** e só fica ativa com a separação ligada.
- O botão abre a mesma janela de marcar área do killfeed, com uma escolha no topo:
  - **Relógio (recomendado)**: "Fica sempre no mesmo lugar e não é coberto pela live."
  - **Código da partida**: "Use só se o relógio não aparecer. Costuma ser pequeno e pode ficar coberto pela sobreposição da live."
- **Testar** mostra o que foi lido (`15:17` ou o código) ou "não li um relógio aqui".
- Com a separação ligada e sem área marcada, exportar pede para marcar a área primeiro.
- O progresso da exportação mostra "Separando partidas…" antes dos cortes.
- A mensagem final diz quantas partidas foram criadas.

### 6.6 Dados salvos **[proposta]**

- A área, o tipo (relógio ou código) e a separação ligada ficam no perfil, como a área do killfeed, porque mudam de streamer para streamer.
- **Partida inteira** fica nas configurações, como o modo de gerar.
- Perfis e configurações antigos abrem com a opção desligada.
- As partidas não são salvas na análise: são calculadas na hora de exportar. Assim, kills adicionadas à mão entram sem problema.

### 6.7 Linha de comando **[proposta]**

`--partidas relogio|codigo`, `--area-partida x,y,w,h` e `--partida-inteira`, com o mesmo comportamento da tela.

## 7. Testes **[proposta]**

- Vídeos gerados nos testes, com um relógio desenhado que avança, some entre partidas e recomeça. Nenhuma VOD real, print de streamer ou nick real.
- Unidades: ler o tempo, ler o código, agrupar (com pausa, kill sem leitura, uma partida só, nenhuma partida), achar as bordas com leituras falhas no meio e montar os nomes das pastas.
- Exportação: subpastas, numeração por partida, vídeo único por partida, partida inteira com a duração esperada, pasta que já existe.
- Na sua VOD, localmente e fora do Git: conferir as partidas encontradas com o que se vê no vídeo.

## 8. Deixado para quem implementar

Tamanho exato dos passos da busca, número de tentativas, organização dos módulos e textos finais da tela, desde que respeitem o que está acima.
