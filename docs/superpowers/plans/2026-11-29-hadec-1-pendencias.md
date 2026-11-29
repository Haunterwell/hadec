# Pendências do motor (revisão final)

Problemas menores, reproduzidos ou apontados na revisão e ainda não corrigidos:
- M1: autor só com números, com o jogador como vítima e outro texto em maiúsculas à direita, pode virar kill falsa.
- M2: vítima só com números ou em alfabeto que o OCR não lê: a kill é perdida. O desenho pede "duvidosa".
- M3: áudio que termina antes do vídeo pode gerar clipe com vídeo desalinhado.
- M4: vídeo que começa depois do áudio: um trecho que falha derruba o vídeo único inteiro.
- M6: só MediaError preserva kills; erro do OCR ou do sistema perde a análise.
- M7: arquivo temporário preso no Windows pode descartar um relatório de exportação bom.
- M8: projeto com caminho de vídeo relativo não abre de outra pasta.
- M9: intervalos irregulares entre quadros-chave não geram aviso.
- M10: `--fps 0` ou negativo não é recusado.

Limites conhecidos:
- Objetivos ignorados só em português.
- Duas vítimas de nomes parecidos cuja troca de linha caia entre duas amostras seguidas ainda podem virar uma kill.
- O mesmo inimigo morto duas vezes em menos de 12 s pode contar uma vez, se as linhas não aparecerem juntas.
