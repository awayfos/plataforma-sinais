"use client";

import { useSyncExternalStore } from "react";

const nada = () => () => {};

/** Há sessão neste navegador? (o cookie de CSRF não é httpOnly; quem decide é o servidor). */
export function useTemSessao(): boolean {
  return useSyncExternalStore(
    nada,
    () => document.cookie.split(";").some((c) => c.trim().startsWith("sinais_csrf=")),
    () => false,
  );
}

function assinarHash(aoMudar: () => void) {
  window.addEventListener("hashchange", aoMudar);
  return () => window.removeEventListener("hashchange", aoMudar);
}

/** Fragmento da URL (#...), vazio no servidor. */
export function useHash(): string {
  return useSyncExternalStore(assinarHash, () => window.location.hash, () => "");
}
