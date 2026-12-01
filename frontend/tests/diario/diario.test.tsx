// Dados SIMULADOS de teste (operações fictícias).
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { BotaoEntrei } from "@/components/diario/BotaoEntrei";
import { horarioBrasiliaParaMs, validarPrint } from "@/components/diario/FormOperacao";
import { Importar } from "@/components/diario/Importar";
import { AVISO_BINANCE, ListaOperacoes, podeEditar } from "@/components/diario/ListaOperacoes";
import type { Operacao } from "@/lib/api/tipos";
import { caminho, simularFetch } from "../apoio/fetch";

const T = Date.UTC(2026, 10, 30, 15, 0, 10);
const op: Operacao = {
  id: 7, simbolo: "BTCUSDT", direcao: "VENDA", expiracao: "1m", corretora: "exnova", entrada_t: T, vencimento_t: T + 50_000,
  preco_entrada: "43120.5", valor_centavos: 2000, payout: 0.88, origem: "toque", nota: "", setup: "", sinal_id: null,
  print_id: null, resultado: "WIN", resultado_fonte: "binance", preco_entrada_binance: "43120.4", preco_final: "43100",
  lucro_centavos: 1760, criado_em: T, editavel_ate: T + 300_000,
};

describe("Entrei (um toque)", () => {
  it("registra com o ativo, a direção e a expiração do sinal e confirma horário e preço", async () => {
    const chamadas = simularFetch((c) => (caminho(c.url) === "/api/diario/entrei" ? { status: 201, corpo: { ...op, resultado: null, resultado_fonte: null } } : undefined));
    const user = userEvent.setup();
    render(<BotaoEntrei simbolo="BTCUSDT" expiracao="1m" direcao="VENDA" sinalId="s1" />);
    await user.click(screen.getByRole("button", { name: "Entrei" }));
    expect(await screen.findByRole("status")).toHaveTextContent("43.120,50");
    expect(chamadas[0]!.corpo).toEqual({ simbolo: "BTCUSDT", direcao: "VENDA", expiracao: "1m", sinal_id: "s1" });
  });

  it("sem sinal: Compra/Venda rápidos com a expiração escolhida; erro do servidor aparece", async () => {
    const chamadas = simularFetch((c) =>
      caminho(c.url) === "/api/diario/entrei" ? { status: 409, corpo: { erro: { codigo: "preco_indisponivel", mensagem: "Preço ao vivo indisponível agora." } } } : undefined,
    );
    const user = userEvent.setup();
    render(<BotaoEntrei simbolo="ETHUSDT" />);
    await user.selectOptions(screen.getByLabelText("Expiração do registro"), "15m");
    await user.click(screen.getByRole("button", { name: "Entrei: Compra" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Preço ao vivo indisponível agora.");
    expect(chamadas[0]!.corpo).toMatchObject({ simbolo: "ETHUSDT", direcao: "COMPRA", expiracao: "15m" });
  });
});

describe("Lista do diário", () => {
  it("mostra o aviso da Binance, o lucro e bloqueia a edição do toque depois de 5 min", () => {
    expect(podeEditar(op, T + 299_000)).toBe(true);
    expect(podeEditar(op, T + 301_000)).toBe(false);
    expect(podeEditar({ ...op, origem: "manual", editavel_ate: null }, T + 10 * 86_400_000)).toBe(true);
    const { rerender } = render(<ListaOperacoes operacoes={[op]} agora={T + 60_000} aoMudar={() => {}} />);
    const linha = screen.getByTestId("operacao-7");
    expect(within(linha).getByText(AVISO_BINANCE)).toBeInTheDocument();
    expect(within(linha).getByText("R$ 17,60")).toBeInTheDocument();
    expect(within(linha).getByRole("button", { name: "Marcar LOSS na operação 7" })).toBeInTheDocument();
    rerender(<ListaOperacoes operacoes={[op]} agora={T + 301_000} aoMudar={() => {}} />);
    // revisão #3: o resultado continua corrigível; só horário/preço do toque travam
    expect(screen.getByRole("button", { name: "Marcar LOSS na operação 7" })).toBeInTheDocument();
    expect(screen.getByText(/horário e preço travados/)).toBeInTheDocument();
  });

  it("marcar resultado manual envia PATCH", async () => {
    const chamadas = simularFetch((c) => (c.metodo === "PATCH" ? { corpo: op } : undefined));
    const aoMudar = vi.fn();
    const user = userEvent.setup();
    render(<ListaOperacoes operacoes={[op]} agora={T} aoMudar={aoMudar} />);
    await user.click(screen.getByRole("button", { name: "Marcar LOSS na operação 7" }));
    await vi.waitFor(() => expect(aoMudar).toHaveBeenCalled());
    expect(caminho(chamadas[0]!.url)).toBe("/api/diario/operacoes/7");
    expect(chamadas[0]!.corpo).toEqual({ resultado: "LOSS" });
  });
});

describe("Lançamento manual e print", () => {
  it("horário digitado é de Brasília; print só PNG/JPEG até 2 MB", () => {
    expect(horarioBrasiliaParaMs("2026-11-30T12:00")).toBe(Date.UTC(2026, 10, 30, 15, 0));
    expect(horarioBrasiliaParaMs("ontem")).toBeNull();
    expect(validarPrint(new File(["x"], "a.png", { type: "image/png" }))).toBeNull();
    expect(validarPrint(new File(["x"], "a.gif", { type: "image/gif" }))).toBe("Envie uma imagem PNG ou JPEG.");
    const grande = new File([new Uint8Array(2 * 1024 * 1024 + 1)], "a.jpg", { type: "image/jpeg" });
    expect(validarPrint(grande)).toBe("O print deve ter no máximo 2 MB.");
  });
});

describe("Importar histórico", () => {
  it("cola, mapeia colunas, pré-visualiza com erros por linha e confirma", async () => {
    const previa = {
      validas: 1, invalidas: 1, duplicadas: 0,
      linhas: [
        { numero: 2, colunas: ["30/11/2026 12:00", "BTC", "Compra", "10"], valida: true, erros: [], duplicada: false,
          dados: { simbolo: "BTCUSDT", direcao: "COMPRA", expiracao: "5m", entrada_t: T, valor_centavos: 1000, resultado: null, payout: null, preco_entrada: null } },
        { numero: 3, colunas: ["x", "XAU"], valida: false, erros: ["Ativo não suportado (V1: BTC e ETH): 'XAU'"], duplicada: false, dados: null },
      ],
    };
    const chamadas = simularFetch((c) => {
      const p = caminho(c.url);
      if (p === "/api/diario/importar/previa") return { corpo: previa };
      if (p === "/api/diario/importar") return { corpo: { importadas: 1, ignoradas: 1 } };
      return undefined;
    });
    const aoImportar = vi.fn();
    const user = userEvent.setup();
    render(<Importar prefs={undefined} aoImportar={aoImportar} />);
    const area = screen.getByLabelText("Tabela copiada da corretora");
    await user.click(area);
    await user.paste("Data\tAtivo\tDireção\tValor\n30/11/2026 12:00\tBTC\tCompra\t10\nx\tXAU\tCompra\t10");
    await user.selectOptions(screen.getByLabelText("Coluna de Valor"), "3");
    await user.click(screen.getByRole("button", { name: "Pré-visualizar" }));
    expect(await screen.findByTestId("resumo-previa")).toHaveTextContent("1 válida(s) · 1 com erro · 0 duplicada(s)");
    expect(screen.getByText(/Ativo não suportado/)).toBeInTheDocument();
    expect(chamadas[0]!.corpo).toMatchObject({ corretora: "exnova", mapeamento: { colunas: { horario: 0, ativo: 1, direcao: 2, valor: 3 }, cabecalho: true } });
    await user.click(screen.getByRole("button", { name: "Confirmar importação de 1" }));
    expect(await screen.findByRole("status")).toHaveTextContent("1 operação(ões) importada(s); 1 ignorada(s).");
    expect(aoImportar).toHaveBeenCalled();
  });

  it("nunca pede credencial e avisa que a leitura do print vem depois", async () => {
    simularFetch((c) => (caminho(c.url) === "/api/diario/prints" ? { status: 201, corpo: { id: 3, tipo: "image/png", tamanho: 9, criado_em: T } } : undefined));
    const user = userEvent.setup();
    render(<Importar prefs={undefined} aoImportar={() => {}} />);
    expect(screen.getByText(/Nunca pedimos login, senha ou token/)).toBeInTheDocument();
    expect(screen.queryByLabelText(/senha/i)).toBeNull();
    await user.upload(screen.getByLabelText("Print do histórico"), new File([new Uint8Array([137, 80, 78, 71])], "h.png", { type: "image/png" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Leitura automática do print em breve");
  });
});
