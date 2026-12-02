// Cache das séries do gráfico por chave (ativo:tempo). Trocar de tempo gráfico mostra na hora o que já foi
// carregado (e recarrega por trás); sem nada em cache, o gráfico continua com a série anterior até a nova
// chegar, em vez de apagar e piscar (B12).
"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { ErroApi, paraErroApi } from "@/lib/api/cliente";

/** Mapa com limite: o menos usado sai primeiro. */
export class CacheLRU<T> {
  private mapa = new Map<string, T>();

  constructor(readonly limite = 12) {}

  obter(chave: string): T | undefined {
    const v = this.mapa.get(chave);
    if (v === undefined) return undefined;
    this.mapa.delete(chave);
    this.mapa.set(chave, v);
    return v;
  }

  /** Lê sem mexer na ordem (seguro durante a renderização). */
  espiar(chave: string): T | undefined {
    return this.mapa.get(chave);
  }

  definir(chave: string, valor: T): void {
    this.mapa.delete(chave);
    this.mapa.set(chave, valor);
    while (this.mapa.size > this.limite) this.mapa.delete(this.mapa.keys().next().value as string);
  }

  apagar(chave: string): void {
    this.mapa.delete(chave);
  }

  get tamanho(): number {
    return this.mapa.size;
  }
}

interface Estado<T> {
  chave: string | null;
  versao: string;
  dados?: T;
  erro?: ErroApi;
}

/**
 * Como `useDados`, mas com cache e sem apagar a tela: `dados` é o da chave atual (resposta ou cache) ou, se
 * ainda não houver, o último exibido; `chaveDados` diz de qual chave ele é (o gráfico usa para não misturar
 * o tempo gráfico novo com as barras do anterior).
 */
export function useDadosEmCache<T>(
  chave: string | null,
  carregar: (sinal: AbortSignal) => Promise<T>,
  cache: CacheLRU<T>,
  revalidar = 0,
) {
  const [estado, setEstado] = useState<Estado<T>>({ chave: null, versao: "" });
  const [versaoLocal, setVersao] = useState(0);
  const versao = `${versaoLocal}:${revalidar}`;
  const carregarRef = useRef(carregar);

  useEffect(() => {
    carregarRef.current = carregar;
  });

  useEffect(() => {
    if (chave === null) return;
    const controle = new AbortController();
    carregarRef.current(controle.signal).then(
      (dados) => {
        if (controle.signal.aborted) return;
        cache.definir(chave, dados);
        setEstado({ chave, versao, dados });
      },
      (e: unknown) => {
        if (!controle.signal.aborted) setEstado((a) => ({ ...a, chave, versao, erro: paraErroApi(e), dados: undefined }));
      },
    );
    return () => controle.abort();
  }, [chave, versao, cache]);

  const recarregar = useCallback(() => setVersao((v) => v + 1), []);
  const mesmaChave = estado.chave === chave;
  const atual = chave === null ? undefined : mesmaChave && estado.dados !== undefined ? estado.dados : cache.espiar(chave);
  const anterior = !mesmaChave && estado.dados !== undefined ? estado : null;
  return {
    dados: atual ?? anterior?.dados,
    chaveDados: atual !== undefined ? chave : (anterior?.chave ?? null),
    erro: mesmaChave && estado.versao === versao ? estado.erro : undefined,
    carregando: chave !== null && !(mesmaChave && estado.versao === versao),
    recarregar,
  };
}
