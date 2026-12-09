# Resultado da etapa exploratória — pullback, 4h/1D e consolidação (2024-11 a 2026-04)

- **Pré-registro:** `docs/pesquisa/preregistro-pullback-mtf.md` (hash dos parâmetros
  `6ed01bf6c831a9b3d8c0a658652e2d7b1350c6da1854a1a6b3e86249d66a3bbc`, código no commit do PR #37).
- **Rodada:** workflow "Pullback MTF", run 48205571710, etapa `exploratoria`, dados oficiais da
  Binance (1m e 1 s), execução da Exnova (entrada em decisão + 2..10 s, vencimento de 15 min, empate
  devolve), payout 0,86 (equilíbrio 53,76%).
- **Primeira rodada (run 48204417196) saiu com n = 0** por um erro do harness (o rótulo da
  expiração era `900` e o avaliador filtrava `15m`). Nenhuma taxa foi vista nela; o erro foi
  corrigido sem tocar em parâmetro nenhum (o hash não mudou) e o relatório agora chama rodada vazia
  de **inválida**. Há um teste ponta a ponta para isso.
- **Estatuto:** exploratória. Nada aqui aprova ou valida; só a confirmatória (2027-01 a 2027-12)
  decide.

## Resultado

**Nenhuma das 32 hipóteses foi aprovada. Não há vantagem demonstrada** em pullback por faixa de
recuo (H1), em seguir a estrutura do 15m a favor do 4h/1D (H2) nem em seguir rompimento de
consolidação (H3). Nenhum teste com n ≥ 300 teve taxa acima do equilíbrio de 53,76%: a maior taxa foi 50,8% (BTC
`H1|5m|50-61.8`, n = 427, Wilson 46,1%–55,5%). O único grupo com taxa acima (52,5%, BTC
`H1|15m|78.6-100`) tem n = 217, abaixo do mínimo, e Wilson inferior de 45,9%.

| Hipótese (ativos juntos, 15 min) | n | Taxa | Wilson 95% |
|---|---|---|---|
| H1, pullback a favor do impulso (5m e 15m, 20 grupos somados; valores recalculados das linhas do relatório, aproximados) | ~7.540 | ~46,8% | ~45,6%–47,9% |
| H2, estrutura 15m a favor do 4h/1D (BTC / ETH) | 7.580 / 7.658 | 49,0% / 49,9% | 47,9%–50,1% / 48,8%–51,0% |
| H2, diferença a favor − contra o 4h/1D (BTC / ETH) | 14.282 / 14.367 | −0,9 p.p. / +0,4 p.p. | p = 0,87 / 0,33 |
| H3, rompimento de consolidação (8 grupos) | 585 a 1.622 por grupo | 41,9% a 48,2% por grupo | todos abaixo do equilíbrio |

Tabela completa dos 32 testes: log da run 48205571710 (job "consolidar"). Por alinhamento (H1 e H3,
descritivo): a favor 47,2% / 45,7%; contra 46,0% / 45,8%; neutro 46,9% / 44,9%. Com expiração de
5 min (hipótese da corretora): H1 48,3%, H2 49,6%, H3 46,4%.

## Leitura honesta

- **Alinhamento com o 4h/1D não melhorou nada** nos dados desta etapa: a favor e contra deram taxas
  praticamente iguais (H2: diferença de −0,9 e +0,4 p.p., p = 0,87 e 0,33). Isto sustenta o texto
  atual da Leitura (descritiva, o alinhamento só reduz o peso da leitura): **o peso reduzido não tem
  respaldo empírico** e continua sendo uma escolha de exibição, não validada.
- **Taxas abaixo de 50%** em H3 (42% a 48%) e em H1 em vários grupos: seguir o rompimento, ou a
  retomada do pullback, perdeu mais do que ganhou nesta amostra. Isto é **uma observação feita depois
  de ver os dados**: operar o lado contrário **não** é uma hipótese pré-registrada nem está
  confirmada. Se alguém quiser testá-la, precisa de uma nova versão do pré-registro, escrita antes e
  avaliada só em meses ainda não vistos (2027). Pontos que um revisor deve checar antes de levá-la a
  sério: o custo de entrada 2..10 s depois do candle que dispara (o preço já andou), a recusa por
  tolerância de ATR (4.700 a 6.100 operações por ativo foram recusadas, de ~44.000 eventos) e o fato
  de que parte dos rompimentos coincide com picos de volatilidade.
- **n por faixa de H1 no 15m ficou entre ~190 e ~310 em 18 meses**: a regra de n ≥ 300 já barraria
  vários grupos mesmo se houvesse efeito. Em 12 meses de confirmatória, quase todos ficariam
  "inconclusivos". É o custo de dividir H1 em cinco faixas × dois tempos × dois ativos; fica
  registrado para uma eventual versão 2.
- Nada disso muda o produto: a Leitura segue descritiva ("Leitura descritiva — não é sinal") e
  nenhum sinal é publicado.

## Reexecução com inferência por dia (Emenda 1)

Depois da revisão do PR, a inferência passou a **reamostrar dias** (eventos do mesmo dia partilham
o regime; ver a Emenda 1 do pré-registro) e as fontes foram fixadas por SHA-256. As mesmas 32
hipóteses e os mesmos dados foram rodados de novo (run da etapa `exploratoria` no commit do PR
posterior a `29c3a9f`). **O resultado não mudou: nenhuma das 32 foi aprovada.** Os ICs por dia
ficaram praticamente iguais aos Wilson ingênuos (a diferença é de 0,1 a 0,5 ponto percentual),
porque os eventos desta amostra têm no máximo ~1 evento por dia por grupo nos grupos de H1/H3; em
H2, com ~21 eventos por dia, o IC por dia (BTC 47,9%–50,0%; ETH 49,0%–50,9%) também ficou bem abaixo
de 53,76%, e `H2|dif` deu p = 0,88 (BTC) e 0,29 (ETH). Como o resultado v1 já era conhecido quando a
Emenda 1 foi escrita, esta reexecução **não é um teste novo**: serve para mostrar que a conclusão não
dependia da suposição de independência. Só a etapa confirmatória (2027) decide.
