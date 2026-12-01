// Correções da revisão do PR #21 (dados SIMULADOS de teste).
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { BotaoEntrei } from "@/components/diario/BotaoEntrei";
import { Diario } from "@/components/diario/Diario";
import { EstatisticasDiario } from "@/components/diario/EstatisticasDiario";
import { Importar } from "@/components/diario/Importar";
import { ListaOperacoes } from "@/components/diario/ListaOperacoes";
import { GestaoRisco } from "@/components/risco/GestaoRisco";
import { AreaSinais } from "@/components/sinais/AreaSinais";
import { SeloResultado } from "@/components/sinais/SeloResultado";
import type { Operacao, ResumoDiario, SinalAoVivo } from "@/lib/api/tipos";
import { caminho, simularFetch } from "../apoio/fetch";

const T = Date.UTC(2026, 10, 30, 15, 0, 10);
const op: Operacao = {
  id: 7, simbolo: "BTCUSDT", direcao: "VENDA", expiracao: "1m", corretora: "exnova", entrada_t: T, vencimento_t: T + 50_000,
  preco_entrada: "43120.5", valor_centavos: 2000, payout: 0.88, origem: "toque", nota: "", setup: "", sinal_id: null,
  print_id: 3, resultado: "WIN", resultado_fonte: "binance", preco_entrada_binance: "43120.4", preco_final: "43100",
  lucro_centavos: 1760, criado_em: T, editavel_ate: T + 300_000,
};
const vazio: ResumoDiario = {
  n: 0, win: 0, loss: 0, empate: 0, sem_dado: 0, pendentes: 0, taxa: null, wilson_inf: null, wilson_sup: null, lucro_centavos: 0,
  apostado_centavos: 0, payout_medio: null, equilibrio: null, acima_do_equilibrio: null, maior_seq_win: 0, maior_seq_loss: 0,
  seq_atual: 0, por_expiracao: [], por_hora: [], por_dia_semana: [], por_setup: [],
};

describe("#3 resultado sempre corrigível", () => {
  it("depois de 5 min os botões WIN/LOSS continuam; mostra o preço de entrada usado pela Binance", () => {
    render(<ListaOperacoes operacoes={[op]} agora={T + 3_600_000} aoMudar={() => {}} />);
    const linha = screen.getByTestId("operacao-7");
    expect(within(linha).getByRole("button", { name: "Marcar LOSS na operação 7" })).toBeInTheDocument();
    expect(within(linha).getByText(/Binance: 43\.120,40/)).toBeInTheDocument();
    expect(within(linha).getByRole("button", { name: "Remover print da operação 7" })).toBeInTheDocument();
  });
});

describe("#5 importação: possível duplicada, confirmar uma vez, print só na confirmação", () => {
  it("marca a possível duplicada, envia as confirmadas e só sobe o print ao confirmar", async () => {
    const previa = {
      validas: 0, invalidas: 0, duplicadas: 0, possiveis_duplicadas: 1, excedentes: 0,
      linhas: [{ numero: 1, colunas: [], valida: false, erros: ["Possível duplicada"], duplicada: false, possivel_duplicada: true,
        dados: { simbolo: "BTCUSDT", direcao: "COMPRA", expiracao: "5m", entrada_t: T, valor_centavos: 1000, resultado: null, payout: null, preco_entrada: null } }],
    };
    let liberar: () => void = () => {};
    const chamadas = simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/diario/importar/previa") return { corpo: previa };
      if (p === "/api/diario/prints") return { status: 201, corpo: { id: 9, tipo: "image/png", tamanho: 4, criado_em: T } };
      if (p === "/api/diario/importar") return { corpo: { importadas: 1, ignoradas: 0 } };
      return undefined;
    });
    const fetchOriginal = globalThis.fetch;
    vi.stubGlobal("fetch", async (u: RequestInfo | URL, init?: RequestInit) => {
      if (caminho(String(u)) === "/api/diario/importar") await new Promise<void>((r) => (liberar = r));
      return fetchOriginal(u, init);
    });
    const user = userEvent.setup();
    render(<Importar prefs={undefined} aoImportar={() => {}} />);
    await user.upload(screen.getByLabelText("Print do histórico"), new File([new Uint8Array([137, 80, 78, 71])], "h.png", { type: "image/png" }));
    expect(chamadas.some((c) => caminho(c.url) === "/api/diario/prints")).toBe(false);
    await user.click(screen.getByLabelText("Tabela copiada da corretora"));
    await user.paste("30/11/2026 12:00\tBTC\tCompra\t10");
    await user.click(screen.getByRole("button", { name: "Pré-visualizar" }));
    await user.click(await screen.findByLabelText("Importar a linha 1 mesmo assim"));
    const confirmar = screen.getByRole("button", { name: "Confirmar importação de 1" });
    await user.click(confirmar);
    expect(confirmar).toBeDisabled();
    liberar();
    expect(await screen.findByText(/1 operação\(ões\) importada\(s\)/)).toBeInTheDocument();
    const imp = chamadas.find((c) => caminho(c.url) === "/api/diario/importar")!;
    expect(imp.corpo).toMatchObject({ confirmar: [1], print_id: 9 });
  });

  it("#9 pergunta se o resultado numérico é lucro líquido ou retorno bruto", async () => {
    const chamadas = simularFetch((c) => (caminho(c.url) === "/api/diario/importar/previa" ? { corpo: { validas: 0, invalidas: 0, duplicadas: 0, possiveis_duplicadas: 0, excedentes: 0, linhas: [] } } : undefined));
    const user = userEvent.setup();
    render(<Importar prefs={undefined} aoImportar={() => {}} />);
    await user.click(screen.getByLabelText("Tabela copiada da corretora"));
    await user.paste("30/11/2026 12:00\tBTC\tCompra\t10\t8,60");
    await user.selectOptions(screen.getByLabelText("Coluna de Resultado ou lucro"), "4");
    await user.selectOptions(screen.getByLabelText("O número do resultado é"), "retorno_bruto");
    await user.click(screen.getByRole("button", { name: "Pré-visualizar" }));
    await vi.waitFor(() => expect(chamadas.length).toBe(1));
    expect(chamadas[0]!.corpo).toMatchObject({ mapeamento: { resultado_tipo: "retorno_bruto", colunas: { resultado: 4 } } });
  });
});

describe("menores", () => {
  it("texto negativo só quando o Wilson superior fica abaixo do equilíbrio", () => {
    const base = { ...vazio, win: 50, loss: 50, n: 100, taxa: 0.5, equilibrio: 0.5376, payout_medio: 0.86 };
    const { rerender } = render(<EstatisticasDiario r={{ ...base, wilson_inf: 0.4, wilson_sup: 0.6, acima_do_equilibrio: false }} />);
    expect(screen.queryByText(/Abaixo do equilíbrio/)).toBeNull();
    expect(screen.getByText(/Inconclusivo/)).toBeInTheDocument();
    rerender(<EstatisticasDiario r={{ ...base, wilson_inf: 0.3, wilson_sup: 0.5, acima_do_equilibrio: false }} />);
    expect(screen.getByText(/Abaixo do equilíbrio/)).toBeInTheDocument();
  });

  it("Entrei do cartão fica desativado depois do fim da janela", () => {
    render(<BotaoEntrei simbolo="BTCUSDT" expiracao="1m" direcao="VENDA" ate={T} agora={T + 1} />);
    expect(screen.getByRole("button", { name: "Entrei" })).toBeDisabled();
  });

  it("taxa da área de sinais rotulada com o n; recusas pré-registradas têm selo próprio", () => {
    const s: SinalAoVivo = {
      id: "a", estrategia: "e", simbolo: "BTCUSDT", expiracao: "15m", direcao: "VENDA", modo: "sombra", decisao_t: T, janela_ate: T + 1,
      preco_referencia: "1", tolerancia: null, vencimento_t: T + 2, entrada_t: T + 1, preco_entrada: null, preco_final: null,
      resultado: "FORA_DA_JANELA", liquidado_em: T,
    };
    render(<AreaSinais sinais={[s, { ...s, id: "b", resultado: "WIN" }]} agora={T} />);
    expect(screen.getByTestId("resumo-area")).toHaveTextContent("Taxa de acerto (n = 1)");
    render(<SeloResultado resultado="FORA_DA_TOLERANCIA" />);
    expect(screen.getByText("FORA DA TOLERÂNCIA")).toBeInTheDocument();
  });

  it("abas do diário são tablist/tab", async () => {
    simularFetch(() => undefined);
    render(<Diario />);
    const abas = screen.getByRole("tablist", { name: "Seções do diário" });
    expect(within(abas).getAllByRole("tab")).toHaveLength(4);
    expect(within(abas).getByRole("tab", { name: "Operações" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tabpanel")).toBeInTheDocument();
  });

  it("calculadora de risco começa pelo diário e avisa acima de 5%", async () => {
    simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/diario/preferencias") return { corpo: { corretora: "exnova", payout: null, valor_centavos: null, banca_centavos: 50_000, risco_pct: 6, stop_perda_centavos: null, stop_ganho_centavos: null, max_perdas_seguidas: 3, consentimento_dados: false, mapeamentos: {} } };
      if (p === "/api/diario/estatisticas") return { corpo: { ...vazio, win: 6, loss: 4, taxa: 0.6, payout_medio: 0.88 } };
      if (p === "/api/diario/risco") return { corpo: { dia_inicio: 0, operacoes_dia: 0, resultado_dia_centavos: 0, perdas_seguidas: 0, stop_perda_atingido: false, stop_ganho_atingido: false, pare_por_hoje: false, mensagens: [] } };
      return undefined;
    });
    render(<GestaoRisco />);
    expect(await screen.findByDisplayValue("88")).toBeInTheDocument();
    expect(screen.getByLabelText("Sua taxa de acerto (%)")).toHaveValue("60");
    expect(screen.getByLabelText("Banca (R$)")).toHaveValue("500,00");
    expect(screen.getByTestId("aviso-risco-alto")).toHaveTextContent("acima de 5%");
  });
});
