"use client";

import { useEffect, useState, useSyncExternalStore } from "react";

const CHAVE_DISPENSA = "sinais_dica_instalar";

interface EventoInstalar extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

function ehIos(): boolean {
  return /iphone|ipad|ipod/i.test(navigator.userAgent) && !/crios|fxios/i.test(navigator.userAgent);
}

function instalado(): boolean {
  return (
    window.matchMedia("(display-mode: standalone)").matches ||
    (navigator as Navigator & { standalone?: boolean }).standalone === true
  );
}

const nada = () => () => {};

/** Registra o service worker (produção) e mostra a dica "Adicionar à tela inicial" uma vez. */
export function Pwa() {
  const [evento, setEvento] = useState<EventoInstalar | null>(null);
  const [dispensada, setDispensada] = useState(false);
  const podeDicaIos = useSyncExternalStore(
    nada,
    () => ehIos() && !instalado() && localStorage.getItem(CHAVE_DISPENSA) === null,
    () => false,
  );

  useEffect(() => {
    if (process.env.NODE_ENV === "production" && "serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/sw.js").catch(() => undefined);
    }
    const aoPedir = (e: Event) => {
      e.preventDefault();
      if (localStorage.getItem(CHAVE_DISPENSA) === null && !instalado()) setEvento(e as EventoInstalar);
    };
    window.addEventListener("beforeinstallprompt", aoPedir);
    return () => window.removeEventListener("beforeinstallprompt", aoPedir);
  }, []);

  function dispensar() {
    localStorage.setItem(CHAVE_DISPENSA, "1");
    setDispensada(true);
    setEvento(null);
  }

  async function instalar() {
    if (!evento) return;
    await evento.prompt();
    await evento.userChoice;
    dispensar();
  }

  if (dispensada || (!evento && !podeDicaIos)) return null;
  return (
    <div
      role="dialog"
      aria-label="Adicionar à tela inicial"
      className="fixed inset-x-3 bottom-12 z-50 mx-auto max-w-md rounded-lg border border-borda-forte bg-painel-2 p-4 text-sm shadow-2xl sm:bottom-14"
    >
      <p className="font-semibold">Adicionar à tela inicial</p>
      <p className="mt-1 text-suave">
        {evento
          ? "Instale a Plataforma Sinais como um app: abre mais rápido e em tela cheia."
          : "No iPhone: toque em Compartilhar (o quadrado com a seta) e depois em “Adicionar à Tela de Início”."}
      </p>
      <div className="mt-3 flex justify-end gap-2">
        <button type="button" onClick={dispensar} className="rounded px-3 py-1.5 text-xs font-medium text-suave hover:text-texto">
          Agora não
        </button>
        {evento && (
          <button type="button" onClick={() => void instalar()} className="rounded-md bg-ouro px-3 py-1.5 text-xs font-semibold text-fundo">
            Instalar
          </button>
        )}
      </div>
    </div>
  );
}
