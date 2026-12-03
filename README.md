<p align="center"><img src="docs/img/icon.png" width="96" alt="HADEC"></p>

# HADEC - Deadlock vod cut

[English](README.en.md) | **Português**

Encontra as kills de um jogador em uma VOD de Deadlock e corta cada uma, **sem perder qualidade**.

> Versão de teste (pré-release). [Tutorial passo a passo](docs/TUTORIAL.md)

![Tela principal](docs/img/1-principal-pt.png)

## O que faz

- Lê o killfeed do vídeo e encontra só as kills do nickname que você informar.
- Diz quantas kills achou e pergunta se quer cortar todas. Dá para escolher, adicionar e ajustar cada uma.
- Corta sem recodificar: mesma resolução, mesma qualidade. O vídeo original nunca é alterado.
- Você define os segundos antes e depois, clipes separados ou vídeo único, pasta e nome dos arquivos.
- Modo Campeonato: procura as kills de vários jogadores numa análise só, junta as kills do mesmo jogador feitas em até 30 s e grava uma pasta por jogador.
- Ignora estruturas e eventos, como Guardião, Andador e Bolsa de Almas.
- Lê o texto na CPU ou, se preferir, na placa de vídeo.
- Funciona no seu PC, sem enviar o vídeo para nenhum lugar. Português e inglês.

## Instalar

1. Baixe o `HADEC-Setup-….exe` na página de [Releases](https://github.com/Haunterwell/hadec/releases).
2. Abra o arquivo e siga as telas. Não precisa de administrador, Python nem FFmpeg.

Requer Windows 10 (1903 ou mais novo) ou Windows 11, 64 bits, e cerca de 500 MB.

**Aviso do Windows:** o instalador ainda não tem assinatura digital, então o SmartScreen pode avisar. Antes de abrir, confira se o arquivo é o mesmo da página de Releases:

```powershell
Get-FileHash .\HADEC-Setup-0.2.1.exe
```

O resultado precisa ser igual ao SHA-256 publicado.

## Usar

1. Escolha a VOD em MP4 e, se quiser, o trecho.
2. Digite o nickname do jogador.
3. Marque a área do killfeed e clique em **Testar**.
4. Escolha a pasta de saída e clique em **Analisar**.
5. Responda se quer cortar todas as kills.

Veja o [tutorial](docs/TUTORIAL.md) com imagens.

## Limites conhecidos

- Os textos de objetivos foram conferidos com o jogo em português. Em outros idiomas, acrescente-os em Configurações → Análise.
- A leitura na placa de vídeo foi testada em uma placa AMD.
- O corte começa no quadro-chave anterior, por isso pode começar um pouco antes do pedido.

## Para desenvolvedores

Python 3.13. Coloque uma compilação LGPL do FFmpeg em `vendor/ffmpeg`.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
.venv\Scripts\python -m hadec.gui.app
```

Para gerar o instalador, com PyInstaller e Inno Setup 6: `.venv\Scripts\python installer\build.py`

## Licença

[MIT](LICENSE). Os programas incluídos têm as próprias licenças: veja [NOTICES](installer/NOTICES.txt).

Deadlock é marca da Valve. Este projeto não tem ligação com a Valve nem com a Twitch.
