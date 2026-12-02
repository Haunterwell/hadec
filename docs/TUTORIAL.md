# Tutorial do HADEC

[English](TUTORIAL.en.md) | **Português** | [Voltar ao README](../README.md)

As imagens usam um vídeo e nomes inventados.

## Novidades da versão 0.2.0

- **Prévia na tela principal:** a VOD aparece na própria janela. Você arrasta a área do killfeed sobre o quadro, testa a leitura e pode usar a área sugerida. Veja o [passo 3](#3-marque-a-área-do-killfeed).
- **Separar por partida:** o HADEC lê o relógio da partida e grava os clipes de cada partida numa pasta própria, com a partida inteira se quiser. Veja [Separar por partida](#separar-por-partida-opcional).
- **Campeonato:** procura as kills de vários jogadores numa análise só, junta as kills do mesmo jogador feitas em até 30 segundos e grava uma pasta por jogador. Veja [Campeonato](#campeonato-opcional).

## 1. Tenha a VOD no PC

O HADEC trabalha com um arquivo **MP4** já baixado. Use vídeos seus ou que você tenha permissão para usar.

Quanto melhor a qualidade, melhor a leitura: prefira 1080p.

## 2. Escolha o vídeo e o jogador

![Tela principal](img/1-principal-pt.png)

1. Arraste o MP4 para a janela ou clique em **Escolher…**. A VOD aparece na prévia, à esquerda.
2. Em **Analisar de** e **até**, deixe o vídeo inteiro ou escolha um trecho. Um trecho curto é bom para o primeiro teste.
3. Em **Nickname**, digite o nome como aparece no killfeed.
4. Em **Outros nomes**, coloque outros nicks da mesma pessoa, separados por vírgula (opcional).

**Tolerância** é a semelhança mínima entre o texto lido e o nickname. O padrão, 80, costuma servir. Se faltarem kills, diminua um pouco; se aparecerem kills de outra pessoa, aumente.

## 3. Marque a área do killfeed

A área do killfeed é marcada na própria prévia. Enquanto você não marca, aparece uma sugestão tracejada; se ela já cobre o killfeed, clique em **Usar sugestão**.

1. Use a barra abaixo do quadro, ou o campo de horário ao lado dela, para ir até um momento em que o killfeed apareça.
2. Arraste um retângulo sobre ele. Deixe caber todas as linhas, mas sem sobrar muito: uma área menor é lida mais rápido.
3. Clique em **Testar** e confira a lista abaixo da prévia:
   - **kill do jogador**: será cortada;
   - **objetivo ignorado**: estrutura ou evento, não conta;
   - **morte do jogador** e **outra linha**: não contam.

**Salvar perfil…** guarda o nick, a área e os segundos para a próxima vez.

## 4. Ajuste os cortes

- **Antes da kill** e **Depois da kill**: segundos de cada lado.
- **Juntar kills próximas**: duas kills seguidas viram um clipe só.
- **Gerar**: clipes separados, vídeo único ou os dois.
- **Pasta de saída**: onde os clipes serão gravados.

### Separar por partida (opcional)

Uma VOD costuma ter várias partidas. Ligue **Separar por partida** para que cada uma ganhe uma pasta própria.

![Relógio na prévia](img/2-relogio-pt.png)

1. Abaixo da prévia, em **Ajustar**, clique em **Relógio**. O retângulo verde passa a ser o que você arrasta.
2. Deixe **Relógio (recomendado)** escolhido e arraste um retângulo sobre o relógio da partida, no topo da tela. Clique em **Testar**: deve aparecer o tempo, como `Lido: 15:46`.
3. Use **Código da partida** só se o relógio não aparecer. O código costuma ser pequeno e pode ficar coberto pela sobreposição da live.
4. Clique em **Killfeed** para voltar a ajustar a área do killfeed.

Ao exportar, o HADEC lê o relógio em cada kill e cria pastas como `Partida 1 - 02-12-2026`, com a data do dia do corte. Os clipes de cada partida ficam na pasta dela.

Marque **Partida inteira** para gravar também a partida do começo ao fim (`Partida 1 - completa.mp4`). Os segundos de **Antes da kill** e **Depois da kill** viram uma margem no começo e no fim. Uma partida inteira ocupa bastante espaço: cerca de 2 GB para 35 minutos em 1080p.

Só aparecem partidas em que o jogador fez pelo menos uma kill.

### Campeonato (opcional)

Para montar os melhores momentos de um campeonato, com as kills de vários jogadores de uma vez.

![Campeonato ligado](img/7-campeonato-pt.png)

1. Em **Cortes**, ligue **Campeonato**. Os campos **Nickname** e **Outros nomes** dão lugar a **Jogadores**.
2. Escreva um jogador por linha. Se o killfeed costuma ler o nome de outro jeito, coloque as outras formas depois de vírgula, na mesma linha: `ALECRIM, ALECR1M`. O primeiro nome é o que vai nas pastas e nos arquivos.
3. Clique em **Testar** na prévia: cada linha diz de quem é a kill, como `TROVAO → ALECRIM: kill de TROVAO`.
4. Analise uma vez só. No fim, a contagem sai por jogador: `ALECRIM 3 kills, TROVAO 1, VENTANIA 1 (3 clipes).`

Kills do mesmo jogador com até 30 segundos entre uma e a próxima viram um clipe só, bom para as multikills. Kills de jogadores diferentes nunca se juntam. Por isso, **Juntar kills próximas** fica desligada enquanto o Campeonato estiver ligado.

Cada jogador ganha uma pasta com os clipes dele:

```
Clipes/
  ALECRIM/  ALECRIM_01_00h00m12s_3kills.mp4
  TROVAO/   TROVAO_01_00h00m22s_ALECRIM.mp4
```

Com **Separar por partida**, as pastas dos jogadores ficam dentro da pasta de cada partida. Em **Gerar → Vídeo único**, cada jogador ganha o seu (`ALECRIM_todas.mp4`). Na revisão, a coluna **Jogador** mostra de quem é cada kill, e **Adicionar kill aqui** pergunta de qual jogador ela é.

Use **Salvar perfil…** para guardar a lista e reaproveitar em outro dia do campeonato. Se esquecer um jogador, acrescente o nome e analise de novo.

## 5. Analise

Clique em **Analisar** e acompanhe o progresso. Dá para cancelar: as kills já encontradas são mantidas.

No fim, o HADEC diz quantas kills achou e pergunta:

![Pergunta](img/3-pergunta-pt.png)

- **Cortar todas**: exporta tudo.
- **Só confirmadas**: aparece quando há kills duvidosas e deixa essas de fora.
- **Escolher quais…**: abre a revisão.
- **Agora não**: a análise fica salva. Para voltar a ela, use **Arquivo → Abrir análise anterior…**.

Uma kill é **duvidosa** quando o nome foi lido com pouca certeza. Vale conferir antes de cortar.

## 6. Escolha e ajuste as kills

![Revisão](img/4-revisao-pt.png)

- Clique em uma kill para ver o momento no vídeo.
- Desmarque **Cortar** nas que não quer.
- Mude os segundos **Antes** e **Depois** de cada uma.
- Faltou alguma? Pare o vídeo no momento e clique em **Adicionar kill aqui**.
- **Início real** mostra onde o corte começa. Ele fica no quadro-chave anterior para não perder qualidade.

Clique em **Exportar marcadas**.

## 7. Pronto

![Exportado](img/5-exportado-pt.png)

Clique em **Abrir pasta** para ver os clipes. O vídeo original não é alterado, e arquivos que já existem não são substituídos.

## Deixar mais rápido

![Configurações](img/6-config-pt.png)

Em **Configurações → Configurações… → Análise**, mude **Leitura do texto (OCR)** para **Placa de vídeo (GPU)**. Se a placa falhar ou for mais lenta, o HADEC usa a CPU e avisa.

## Problemas comuns

| Problema | O que fazer |
|---|---|
| Nenhuma kill encontrada | Confira o nickname e a área com **Testar**. O resultado mostra os nomes mais lidos. |
| "Não achei o relógio; os clipes ficaram direto na pasta" | Em **Ajustar → Relógio**, confira a área com **Testar**. Se a sobreposição da live cobre o relógio, use **Código da partida**. |
| Campeonato: um jogador ficou sem kills | Pare a prévia num momento em que ele mata e clique em **Testar**. Coloque o nome como foi lido depois de vírgula, na linha dele. |
| Campeonato: a kill foi para o jogador errado | Nomes muito parecidos se confundem. Aumente um pouco a **Tolerância** ou acrescente as outras formas do nome certo. |
| Campeonato: esqueci um jogador | Acrescente o nome na lista e analise de novo. A análise anterior continua salva. |
| Uma estrutura contou como kill | Acrescente o texto, como aparece no killfeed, em **Objetivos ignorados**. |
| O killfeed muda de lugar durante a VOD | Analise por trechos e marque a área em cada um. |
| "O vídeo terminou antes do esperado" | O arquivo pode estar incompleto: baixe de novo. |
| O programa fechou sozinho com a GPU ligada | Abra de novo, volte para **CPU** e atualize o driver da placa. |
| O Windows avisou ao instalar | O instalador não tem assinatura. Confira o SHA-256, como explica o [README](../README.md). |
