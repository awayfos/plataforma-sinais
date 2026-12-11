# Fase 20: Leitura da IA em semáforo de condição

Redesenho do painel direito do terminal (variante A "Semáforo de condição" aprovada pelo cliente).
Referência visual: `docs/design/2026-12-10-leitura-semaforo.html` (a variante B não foi feita; o
estado "MISTO" do desenho virou **ESPERAR**).

## Regras (única fonte: `backend/src/sinais/analise/condicao.py`)

O estado, o checklist e os níveis são derivados **no backend, por regra**, dos campos que a
`Analise` e a `Leitura` já têm, e expostos em `Leitura.condicao` (`docs/api/contrato-v1.md`). O
frontend só mostra o que a API devolve. Limiares **de exibição, não validados**.

| Estado | Quando |
| --- | --- |
| SEM CONDIÇÃO | só dados insuficientes: sem 4h/1D, sem a tendência do 15m ou do 5m |
| CONDIÇÃO DE ALTA / BAIXA | os cinco itens do checklist ✓ e a leitura não é contra o 4h/1D |
| ESPERAR | todo o resto (conflito, direção parcial, itens faltando, nenhuma direção) |

Checklist "o que falta para uma condição clara" (✓, ✗ ou "sem dados"): 4h/1D na direção de
referência; tendência do 15m; rompimento de BOS/CHoCH de até 15 min na direção; volume relativo
acima de 1,0; 5m alinhado ao 15m. Direção de referência: 4h/1D, senão 15m, senão viés da leitura.

Régua de tempos: 1m 5m 15m 1h (peso menor) e 4h 1D (peso maior, visualmente dominantes). Expiração
de 5–15 min: repete o estado. Barra de preço: resistência e suporte (ou a faixa de consolidação).

### Níveis de referência

Dentro do cartão fixo, com o aviso "Níveis de estrutura — não são sinal nem garantia". Descritivos,
arredondados às casas do ativo, com distância ao preço (em preço e ATR 1m). Nível ausente é omitido;
sem nenhum, "sem dados". Baixa: zona de referência (resistência, topo da faixa, nível do BOS de baixa
ou zona de Fibonacci 38,2%–61,8% de pullback acima do preço), confirmação (suporte abaixo) e
invalidação (nível estrutural acima da zona). Alta: espelho. ESPERAR: "acima de X: condição de alta" /
"abaixo de Y: condição de baixa". SEM CONDIÇÃO: nenhum.

Limitação: a API não guarda o instante do último toque de regiões e de Fibonacci; só o nível de um
BOS/CHoCH tem "rompido há N min". O painel mostra "último toque: sem dados" nos demais.

### Sinal validado

`GET /api/analise` traz `sinal_validado {aprovada, estrategias}` do registro de modelos (campeão por
expiração do plano). O bloco trancado "Nenhuma estratégia aprovada ainda" só aparece com
`aprovada = false`; sem o campo, "sem dados". O canal ao vivo não traz o campo, então o painel usa o
valor da última leitura REST.

### Cópia do pullback

"recuo perto de N%" só a menos de 5 pontos percentuais do nível de Fibonacci; senão "recuo raso (X%),
abaixo de 23,6%", "recuo de X%, entre A% e B%" ou "recuo fundo (X%), acima de 78,6%".

### Amplitude do próximo candle (só magnitude)

`backend/src/sinais/analise/amplitude.py`: para 1m, 5m e 15m, intervalos (50% e 80%) de |fechamento −
abertura| e de máxima − mínima, em preço. Modelo causal e determinístico sobre os 1m fechados: fator de
sazonalidade por hora UTC (estimado só no treino, com encolhimento), EWMA (λ = 0,94) dos retornos
dessazonalizados e quantis dos resíduos padronizados do histórico. Regime baixa/normal/alta por
percentil (≤ 25 / ≥ 75). Sem 2 dias de histórico: "sem dados".

Calibração: `persistencia/cobertura_amplitude.py` guarda cada previsão (Redis) e, quando o candle fecha,
se a amplitude caiu no intervalo de 80%; o painel mostra a taxa dos últimos 30 dias, ou "calibrando
(n<300)" com menos de 300 amostras. Offline: `cobertura_walk_forward` (treina na 1ª metade, mede na
2ª) roda em `tests/unit/analise/test_amplitude.py` sobre série SINTÉTICA (faixa aceita 74%–86%). Não há
histórico real no CI; a cobertura real só aparece ao vivo.

Limitação: a previsão exibida vale para "os próximos k minutos" a cada minuto; a cobertura mede só as
previsões emitidas na abertura alinhada de cada candle. Sem direção, sem probabilidade.

## Frontend

Cartão fixo (`sticky`), A favor / Contra com contagem, Situação agora, bloco "Sinal validado",
"Detalhes" recolhido (regiões, estrutura, volume e fluxo, pullback), e Ativo, Favoritos e Análise
completa recolhidos no fim. A lista de frases duplicada no topo (`analise.resumo`) saiu.

## Testes

`backend/tests/unit/analise/test_condicao.py` (cada estado, cada item, níveis por estado),
`test_leitura.py` (cópia do pullback), `tests/unit/api/test_rotas.py` (aprovação real);
`frontend/tests/terminal/cartao-condicao.test.tsx`; Playwright `frontend/e2e/leitura-semaforo.spec.ts`.
