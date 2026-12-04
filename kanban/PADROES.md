# Padroes de julgamento do projeto

## A ordem dos commits se julga pela propriedade, nao pela contagem

O molde `test:` -> `feat:`/`fix:` -> `docs:` existe para garantir **uma** coisa: o vermelho de cada fatia foi
commitado antes do verde dela, de modo que a prova e anterior ao codigo e da para reexecutar o vermelho num
commit destacado. Julgue essa propriedade, e so ela.

Nao sao desvio, e nao geram ressalva:
- **mais de um `test:` antes de um `feat:`**, quando a fatia tem mais de um grupo de vermelho legitimo;
- **`refactor:` depois do verde da propria fatia**, inclusive para remover condicao redundante que o
  implementador achou sozinho (e o caminho certo: melhor que deixar como ressalva);
- **`docs:` antes do `fix:`**, quando o documento corrigido e o oraculo do teste e estava errado;
- **uma volta sem `fix:`**, quando o parecer reprovou por falta de prova e nao por comportamento: ela entrega
  `test:` e `docs:`, e isso e o desenho correto.

E desvio, e vale ressalva: verde commitado antes do vermelho da mesma fatia, assercao nova commitada junto com
o codigo que a faz passar (salvo quando o vermelho do meio deixaria a suite vermelha por motivo alheio, e o
relatorio explica), e historia reescrita para parecer com o molde.

Historico: tres ressalvas de processo pela contagem de commits (T-028, T-036, T-038) antes deste padrao
existir. Nao gaste uma quarta.
