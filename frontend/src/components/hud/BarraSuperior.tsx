"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { ROTAS } from "@/components/sessao/Cabecalho";
import { AlternadorModo } from "@/components/sessao/AlternadorModo";
import { AlternadorSimples } from "@/components/simples/AlternadorSimples";
import { useSessao } from "@/components/sessao/ProvedorSessao";
import { useStatusTempoReal } from "@/lib/ws/ProvedorTempoReal";
import type { TemaHud } from "@/lib/hud/layout";
import { Marca } from "@/components/ui/Marca";
import { Icone } from "./Icone";

const STATUS: Record<string, { texto: string; cor: string }> = {
  conectado: { texto: "Ao vivo", cor: "bg-alta" },
  conectando: { texto: "Conectando…", cor: "bg-alerta animate-pulse" },
  reconectando: { texto: "Reconectando…", cor: "bg-alerta animate-pulse" },
  encerrado: { texto: "Desconectado", cor: "bg-baixa" },
  indisponivel: { texto: "Sem tempo real", cor: "bg-baixa" },
  ocioso: { texto: "Em espera", cor: "bg-apagado" },
};

function iniciais(nome: string | undefined): string {
  const p = (nome ?? "").trim().split(/\s+/).filter(Boolean);
  return ((p[0]?.[0] ?? "") + (p.length > 1 ? (p[p.length - 1]![0] ?? "") : (p[0]?.[1] ?? ""))).toUpperCase() || "?";
}

/**
 * Barra superior do HUD: marca, navegação, busca de ativo, preço, variação, estatísticas de 24 h, estado da
 * conexão (com latência quando disponível), Essencial/Avançado, alertas e menu do usuário (tema, sair).
 */
export function BarraSuperior({
  simbolo,
  aoBuscar,
  preco,
  estatisticas,
  latenciaMs,
  alertas = 0,
  aoAbrirAlertas,
  tema,
  aoMudarTema,
}: {
  simbolo: string | null;
  aoBuscar: () => void;
  preco: ReactNode;
  estatisticas: ReactNode;
  latenciaMs?: number | null;
  alertas?: number;
  aoAbrirAlertas: () => void;
  tema: TemaHud;
  aoMudarTema: (t: TemaHud) => void;
}) {
  const caminho = usePathname();
  const { usuario, sair } = useSessao();
  const estado = useStatusTempoReal();
  const status = STATUS[estado]!;
  const [menu, setMenu] = useState(false);
  const raizMenu = useRef<HTMLDivElement>(null);
  const rotas = usuario?.papel === "admin" ? [...ROTAS, { href: "/admin/usuarios", rotulo: "Admin" }] : ROTAS;

  useEffect(() => {
    if (!menu) return;
    const fora = (e: MouseEvent) => !raizMenu.current?.contains(e.target as Node) && setMenu(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setMenu(false);
    document.addEventListener("mousedown", fora);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("mousedown", fora);
      document.removeEventListener("keydown", esc);
    };
  }, [menu]);

  return (
    <header className="flex h-[52px] shrink-0 items-center gap-3 border-b border-borda bg-painel px-3 lg:gap-4">
      <Link href="/terminal" aria-label="RAVORA — Terminal" className="flex shrink-0 items-center">
        <span className="min-[1500px]:hidden">
          <Marca compacta />
        </span>
        <span className="hidden min-[1500px]:inline">
          <Marca />
        </span>
      </Link>
      <nav aria-label="Principal" className="hidden items-center gap-0.5 min-[1100px]:flex">
        {rotas.map((r) => {
          const ativa = caminho === r.href || caminho.startsWith(r.href.replace(/\/usuarios$/, ""));
          return (
            <Link key={r.href} href={r.href} aria-current={ativa ? "page" : undefined} className={`rounded px-2 py-1 text-xs font-medium whitespace-nowrap ${ativa ? "bg-painel-2 text-texto" : "text-apagado hover:text-suave"}`}>
              {r.rotulo}
            </Link>
          );
        })}
      </nav>
      <button type="button" onClick={aoBuscar} aria-label="Buscar ativo" title="Buscar ativo (/ ou Ctrl+K)" className="flex h-8 items-center gap-2 rounded-md border border-borda-forte bg-painel-2 px-3 text-[13px] font-semibold text-texto hover:border-suave">
        <Icone nome="busca" />
        <span className="num">{simbolo ?? "Ativo"}</span>
      </button>
      <div className="flex items-baseline gap-2.5">{preco}</div>
      <div className="hidden min-[1400px]:block">{estatisticas}</div>
      <div className="flex-1" />
      <div className="flex items-center gap-1.5 text-xs whitespace-nowrap text-apagado">
        <span className={`size-[7px] rounded-full ${status.cor}`} aria-hidden="true" />
        <span role="status" aria-live="polite" title={status.texto} className="hidden sm:inline">
          {status.texto}
        </span>
        {estado === "conectado" && latenciaMs != null && (
          <span className="num hidden sm:inline" aria-label={`Latência da API: ${Math.round(latenciaMs)} milissegundos`}>
            · {Math.round(latenciaMs)} ms
          </span>
        )}
      </div>
      <div className="hidden sm:flex sm:items-center sm:gap-2">
        <AlternadorSimples />
        <AlternadorModo />
      </div>
      <button type="button" onClick={aoAbrirAlertas} aria-label={alertas > 0 ? `Alertas (${alertas} ativos)` : "Alertas"} className="relative flex size-8 items-center justify-center rounded-md text-apagado hover:bg-painel-2 hover:text-texto">
        <Icone nome="sino" />
        {alertas > 0 && <span className="num absolute top-0.5 right-0.5 min-w-4 rounded-full bg-baixa px-1 text-[10px] leading-4 font-bold text-white">{alertas}</span>}
      </button>
      <div className="relative" ref={raizMenu}>
        <button type="button" aria-haspopup="menu" aria-expanded={menu} aria-label="Menu do usuário" onClick={() => setMenu((v) => !v)} className="flex size-[30px] items-center justify-center rounded-full bg-painel-2 text-xs font-semibold text-texto hover:ring-1 hover:ring-borda-forte">
          {iniciais(usuario?.nome)}
        </button>
        {menu && (
          <div role="menu" aria-label="Menu do usuário" className="absolute right-0 z-40 mt-2 w-56 rounded-md border border-borda-forte bg-painel p-1 shadow-2xl">
            <p className="truncate px-3 py-1.5 text-[11px] text-apagado">{usuario?.email}</p>
            <button type="button" role="menuitem" onClick={() => aoMudarTema(tema === "escuro" ? "claro" : "escuro")} className="flex w-full items-center gap-2 rounded px-3 py-2 text-left text-[13px] text-suave hover:bg-painel-2 hover:text-texto">
              <Icone nome={tema === "escuro" ? "sol" : "lua"} tamanho={16} />
              {tema === "escuro" ? "Tema claro" : "Tema escuro"}
            </button>
            <div className="min-[1100px]:hidden">
              {rotas.map((r) => (
                <Link key={r.href} role="menuitem" href={r.href} className="block rounded px-3 py-2 text-[13px] text-suave hover:bg-painel-2 hover:text-texto">
                  {r.rotulo}
                </Link>
              ))}
            </div>
            <div className="flex flex-col gap-1.5 px-2 py-1 sm:hidden">
              <AlternadorSimples />
              <AlternadorModo />
            </div>
            <button type="button" role="menuitem" onClick={() => void sair()} className="block w-full rounded px-3 py-2 text-left text-[13px] text-suave hover:bg-painel-2 hover:text-texto">
              Sair
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
