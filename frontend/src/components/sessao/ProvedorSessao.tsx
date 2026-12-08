"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { definirTratadorSessao, ErroApi, paraErroApi } from "@/lib/api/cliente";
import { api } from "@/lib/api/endpoints";
import type { LayoutUsuario, Modo, Usuario } from "@/lib/api/tipos";

interface ValorSessao {
  usuario: Usuario | null;
  erro: ErroApi | null;
  carregando: boolean;
  layout: LayoutUsuario;
  definirModo(modo: Modo): Promise<void>;
  salvarLayout(parcial: Partial<LayoutUsuario>): Promise<void>;
  atualizar(): Promise<void>;
  sair(): Promise<void>;
}

const Contexto = createContext<ValorSessao | null>(null);

const chaveLocal = (id: Usuario["id"]) => `sinais:layout:${id}`;

function lerLayoutLocal(id: Usuario["id"]): LayoutUsuario {
  try {
    const bruto = window.localStorage.getItem(chaveLocal(id));
    return bruto ? (JSON.parse(bruto) as LayoutUsuario) : {};
  } catch {
    return {};
  }
}

/** Layout do servidor primeiro; a cópia local só vale se o servidor ainda não tiver nada salvo. */
function layoutInicial(u: Usuario): LayoutUsuario {
  if (u.layout && Object.keys(u.layout).length > 0) return u.layout;
  return lerLayoutLocal(u.id);
}

/** Espera antes de gravar o layout: alterações rápidas viram uma só requisição. */
export const ATRASO_LAYOUT_MS = 300;

export function irParaLogin() {
  const atual = `${window.location.pathname}${window.location.search}`;
  window.location.assign(`/login?proximo=${encodeURIComponent(atual)}`);
}

export function ProvedorSessao({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [erro, setErro] = useState<ErroApi | null>(null);
  const [carregando, setCarregando] = useState(true);
  const [layout, setLayoutEstado] = useState<LayoutUsuario>({});
  // Layout mais recente (fonte da verdade das mesclagens) e controle da gravação com atraso.
  const layoutRef = useRef<LayoutUsuario>({});
  const usuarioId = useRef<Usuario["id"] | null>(null);
  const temporizador = useRef<ReturnType<typeof setTimeout> | null>(null);
  const emVoo = useRef(false);
  const sujo = useRef(false);
  const esperando = useRef<{ ok: () => void; falha: (e: unknown) => void }[]>([]);

  const setLayout = useCallback((l: LayoutUsuario) => {
    layoutRef.current = l;
    setLayoutEstado(l);
  }, []);

  useEffect(() => {
    definirTratadorSessao({
      aoNaoAutenticado: irParaLogin,
      aoAssinaturaVencida: () => router.replace("/assinatura"),
    });
  }, [router]);

  const atualizar = useCallback(async () => {
    try {
      const u = await api.eu();
      setUsuario(u);
      usuarioId.current = u.id;
      setLayout(layoutInicial(u));
      setErro(null);
    } catch (e) {
      setErro(paraErroApi(e));
    } finally {
      setCarregando(false);
    }
  }, [setLayout]);

  useEffect(() => {
    let vivo = true;
    api.eu().then(
      (u) => {
        if (!vivo) return;
        setUsuario(u);
        usuarioId.current = u.id;
        setLayout(layoutInicial(u));
        setCarregando(false);
      },
      (e: unknown) => {
        if (!vivo) return;
        setErro(paraErroApi(e));
        setCarregando(false);
      },
    );
    return () => {
      vivo = false;
    };
  }, [setLayout]);

  const definirModo = useCallback(async (modo: Modo) => {
    let anterior: Modo | undefined;
    setUsuario((u) => {
      anterior = u?.modo;
      return u ? { ...u, modo } : u;
    });
    try {
      const novo = await api.salvarPreferencias({ modo });
      setUsuario((u) => (u ? { ...u, ...novo, layout: u.layout } : novo));
    } catch (e) {
      setUsuario((u) => (u && anterior ? { ...u, modo: anterior } : u));
      throw e;
    }
  }, []);

  // Uma gravação por vez, sempre com o layout mais recente: o que mudar durante uma requisição em curso
  // vai na seguinte (nunca fora de ordem) e cada gravação já leva todas as mudanças anteriores.
  const gravar = useCallback(async function executar(): Promise<void> {
    if (emVoo.current || !sujo.current) return;
    emVoo.current = true;
    sujo.current = false;
    const donos = esperando.current;
    esperando.current = [];
    try {
      await api.salvarPreferencias({ layout: layoutRef.current });
      for (const d of donos) d.ok();
    } catch (e) {
      for (const d of donos) d.falha(e);
    } finally {
      emVoo.current = false;
      if (sujo.current && !temporizador.current) void executar();
    }
  }, []);

  const salvarLayout = useCallback(
    (parcial: Partial<LayoutUsuario>) => {
      const novo = { ...layoutRef.current, ...parcial };
      setLayout(novo);
      if (usuarioId.current !== null) {
        try {
          window.localStorage.setItem(chaveLocal(usuarioId.current), JSON.stringify(novo));
        } catch {
          // armazenamento indisponível: segue só com o servidor
        }
      }
      sujo.current = true;
      if (temporizador.current) clearTimeout(temporizador.current);
      temporizador.current = setTimeout(() => {
        temporizador.current = null;
        void gravar();
      }, ATRASO_LAYOUT_MS);
      return new Promise<void>((ok, falha) => esperando.current.push({ ok, falha }));
    },
    [gravar, setLayout],
  );

  // Ao sair da tela, não perde o que ainda estava esperando.
  useEffect(
    () => () => {
      if (temporizador.current) {
        clearTimeout(temporizador.current);
        temporizador.current = null;
        void gravar();
      }
    },
    [gravar],
  );

  const sair = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      window.location.assign("/login");
    }
  }, []);

  const valor = useMemo(
    () => ({ usuario, erro, carregando, layout, definirModo, salvarLayout, atualizar, sair }),
    [usuario, erro, carregando, layout, definirModo, salvarLayout, atualizar, sair],
  );

  return <Contexto.Provider value={valor}>{children}</Contexto.Provider>;
}

export function useSessao(): ValorSessao {
  const v = useContext(Contexto);
  if (!v) throw new Error("useSessao fora do ProvedorSessao");
  return v;
}
