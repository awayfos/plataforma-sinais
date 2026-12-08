"use client";

import { useEffect } from "react";
import { ErroApi } from "./api/cliente";
import { api } from "./api/endpoints";
import { negocio } from "./api/negocio";
import { useDados } from "./useDados";

/** Usuário + e-mail verificado; sem sessão, manda para o login e volta para `aqui` depois. */
export function useConta(aqui: string) {
  const r = useDados("conta", async (sinal) => {
    const [usuario, situacao] = await Promise.all([
      api.eu({ semRedirecionar: true, sinal }),
      negocio.situacao(sinal),
    ]);
    return { usuario, verificado: situacao.email_verificado };
  });
  const semSessao = r.erro instanceof ErroApi && r.erro.status === 401;
  useEffect(() => {
    if (semSessao) window.location.assign(`/login?proximo=${encodeURIComponent(aqui)}`);
  }, [semSessao, aqui]);
  return { ...r, semSessao };
}
