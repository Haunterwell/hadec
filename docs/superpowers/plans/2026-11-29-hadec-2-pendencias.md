# HADEC, plano 2: decisões e pendências

A revisão final independente achou 0 críticos, 7 importantes e 20 menores. Os 7 importantes foram
corrigidos com testes de regressão (`tests/test_review_fixes2.py`, `tests/gui/test_review_fixes_gui.py`).

## Decisões

- `SettingsDialog.value()` no lugar de `result()`, que já existe no QDialog.
- `worker.py` e `widgets.py` nasceram na Tarefa 5, porque o Testar precisa deles.
- Os segundos da tela principal, ou de um perfil escolhido depois da análise, valem para as kills que não
  foram ajustadas uma a uma.
- Um arquivo de análise por vídeo, jogador e trecho.
- Contagem parcial só substitui um resultado anterior se o usuário confirmar; parcial vazia nunca substitui.
- Uma só janela do HADEC aberta por vez.

## Pendências menores (adiadas)

- Marcar a área só com o teclado.
- Abrir uma análise deixa a janela sem perfil escolhido.
- Cancelar a exportação espera a cópia do clipe em andamento terminar.
- Início real na revisão é calculado de cima para baixo, cerca de 10 por segundo.
- Alterações não salvas num perfil não são sinalizadas; os campos são lembrados ao fechar.

## Antes de publicar

- Conferir o player numa tela física e o programa em outro computador.
- Testar VODs de pelo menos 3 streamers; textos de objetivos em inglês.
- Conferir se o nome HADEC já é usado.
- Plano 3: instalador, licenças, README em português e inglês, GitHub.
