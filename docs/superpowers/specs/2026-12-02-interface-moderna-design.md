# Interface moderna: desenho

Data: 2026-12-02
Situação: aguardando aprovação do usuário

Legenda: **[você]** = decidido pelo usuário. **[proposta]** = escolha minha, aberta a correção.

## 1. Intenção

Deixar o HADEC com cara de app moderno. **[você]** A tela principal vira um painel com o vídeo em destaque, no estilo de um editor de vídeo (modelo C). **[você]**

## 2. Objetivos

- Tela principal com a prévia da VOD à esquerda e os ajustes à direita, numa tela só. **[você]**
- A prévia é de trabalho: mostra um quadro da VOD com uma barra de tempo, e as áreas do killfeed e do relógio ficam desenhadas por cima. Elas são ajustadas arrastando ali mesmo, com **Testar** ao lado. **[você]**
- Continuar em PySide6 com Qt Widgets, como hoje. **[você]**
- O layout aprovado é o mostrado no modelo "Tela principal no modelo C, com a prévia de trabalho". **[você]**
- As outras janelas ganham o mesmo visual (cantos arredondados, chaves de ligar/desligar, espaçamento), sem mudar como funcionam. **[proposta]**

## 3. Fora do escopo

Qt Quick/QML, animações além de passar o mouse e trocar de estado, mudanças na análise, na exportação ou no que é salvo, tema claro, tocar o vídeo com som.

## 4. O que seria um fracasso

- Perder alguma função que existe hoje: arrastar a VOD, perfis, abrir análise anterior, testar a leitura, cancelar, ver o resultado e cortar, mensagens de problema.
- A prévia travar a janela enquanto carrega um quadro de uma VOD de 10 GB.
- Testar ou marcar a área ficar mais difícil que hoje.
- Texto cortado ou ilegível em português e em inglês, ou em telas de 1366×768.
- Mudar o que é salvo nas configurações, perfis ou análises.

## 5. Abordagens consideradas

1. **Qt Widgets com estilo novo e a tela principal remontada.** Aproveita os componentes atuais, a maior parte dos testes e o `RegionView`. **Escolhida [você]**
2. **Qt Quick (QML).** Animações suaves, mas exige reescrever todas as janelas e testes e aumenta o instalador.

## 6. Como fica

### 6.1 Tela principal **[você, exceto o que está marcado]**

```
┌ HADEC ─────────────────────── Arquivo ▾   Perfil: Streamer ▾   ⚙ Configurações ┐
│ ┌ vod-exemplo.mp4 · 1920×1080 · 60 fps · 2:51:52   [Trocar vídeo…] ┐ ┌ Jogador ──────┐ │
│ │                                                               │ │ Nickname       │ │
│ │   [Relógio]                                                   │ │ Outros nomes   │ │
│ │ [Killfeed]          quadro da VOD                             │ │ Tolerância     │ │
│ │                                                               │ ├ Cortes ───────┤ │
│ │ ◀ ━━━━━━━●──────────── ▶  1:05:21                             │ │ antes · depois │ │
│ │ Ajustar: [Killfeed|Relógio]  [Testar]  resultado do teste     │ │ Gerar ▾        │ │
│ └───────────────────────────────────────────────────────────────┘ │ ◉ Juntar       │ │
│  Analisar de [0:00:00]   até [2:51:52]                            │ ◉ Separar      │ │
│                                                                   │ ○ Partida int. │ │
│                                                                   ├ Pasta ────────┤ │
│                                                                   └───────────────┘ │
│ mensagens / resultado                         [Salvar perfil…]   [ Analisar ]       │
└──────────────────────────────────────────────────────────────────────────────────────┘
```

- **Sem vídeo:** a prévia vira uma área grande "Arraste a VOD aqui" com o botão **Escolher…**. Arrastar continua funcionando em qualquer lugar da janela. **[proposta]**
- **Perfil** sai do grupo do jogador e vai para o topo, como no modelo. **[você]**
- **Relógio:** a escolha **Killfeed / Relógio** e o retângulo do relógio só aparecem com **Separar por partida** ligado. Com ela desligada, a prévia só mostra o killfeed. **[proposta]**
- **Retângulos:** killfeed em âmbar, relógio em verde, cada um com uma etiqueta. Arrastar na prévia redesenha o retângulo da escolha atual. **[proposta]**
- **Testar:** lê só a área escolhida. No killfeed, mostra as linhas como hoje ("ALECRIM → MUSO: kill do jogador"), numa lista curta abaixo da prévia. No relógio, mostra "Lido: 15:17". **[proposta]**
- **Barra de tempo:** ao soltar a barra ou mudar o campo, o quadro é carregado em segundo plano (como hoje na janela de área), sem travar a tela. Começa no meio do trecho a analisar. **[proposta]**
- **Rodapé:** mostra os problemas que impedem analisar (como hoje), o progresso com tempo restante e **Cancelar** durante a análise, e depois o resumo ("ALECRIM fez 11 kills…") com o botão **Cortar…**. **[proposta]**
- **Chaves:** **Juntar kills próximas**, **Separar por partida** e **Partida inteira** viram chaves de ligar/desligar. **[você]**
- **Tamanho:** abre com uns 1100×720 e cabe em 1366×768. Abaixo de uns 1000 de largura, a coluna da direita ganha barra de rolagem em vez de cortar campos. **[proposta]**

### 6.2 Janelas de marcar área **[proposta]**

Saem do fluxo principal, porque a prévia faz o mesmo trabalho. O código delas continua existindo só enquanto algo ainda o usar; o objetivo é removê-las.

### 6.3 Estilo geral **[proposta]**

- Mesmas cores de hoje (fundo escuro e âmbar), que já são a identidade do app.
- Blocos com cantos de 12 px, campos com 8 px, mais espaço entre os grupos e títulos de grupo em letras pequenas maiúsculas.
- Uma chave de ligar/desligar própria (um `QCheckBox` desenhado), usada em todas as janelas.
- Fonte Segoe UI Variable quando existir, senão Segoe UI.
- As janelas de revisão, configurações, exportação e a pergunta "cortar todas?" usam o mesmo estilo, sem mudar a ordem nem o comportamento.

## 7. Testes **[proposta]**

- Os testes de comportamento da janela principal continuam valendo. Só muda como acham os componentes.
- Testes novos: prévia vazia aceita arrastar a VOD; a barra de tempo carrega o quadro em segundo plano; arrastar na prévia muda a área da escolha atual; o relógio só aparece com a separação ligada; Testar lê a área certa; a janela cabe em 1366×768 sem cortar campos.
- Imagens de conferência geradas com um vídeo sintético e nomes inventados, em português e inglês.
- Atualizar as imagens do tutorial e do README com o vídeo gerado e nomes inventados.

## 8. Deixado para quem implementar

Medidas finas de espaçamento, nomes internos dos componentes e como dividir os arquivos, desde que o layout aprovado e o comportamento acima sejam respeitados.
