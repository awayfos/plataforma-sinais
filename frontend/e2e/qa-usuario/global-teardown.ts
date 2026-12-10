import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { DIR, ehConhecido, type Achado, type Severidade } from "./ajuda";

const ORDEM: Severidade[] = ["critica", "alta", "media", "baixa"];

export default function globalTeardown(): void {
  const arq = join(DIR, "achados.jsonl");
  const todos: Achado[] = existsSync(arq)
    ? readFileSync(arq, "utf8").split("\n").filter(Boolean).map((l) => JSON.parse(l) as Achado)
    : [];
  const unicos = new Map<string, Achado & { viewports: Set<string> }>();
  for (const a of todos) {
    const k = `${a.pagina}|${a.acao}|${a.esperado}|${a.obtido}`;
    const atual = unicos.get(k);
    if (atual) atual.viewports.add(a.viewport);
    else unicos.set(k, { ...a, viewports: new Set([a.viewport]) });
  }
  const lista = [...unicos.values()].sort((x, y) => ORDEM.indexOf(x.severidade) - ORDEM.indexOf(y.severidade));
  const out = (t: string) => process.stdout.write(`${t}\n`);
  out("QA-TABELA ===== ACHADOS (severidade | viewports | página | ação | esperado | obtido) =====");
  for (const a of lista) {
    const dono = ehConhecido(a);
    out(`QA-TABELA ${a.severidade} | ${[...a.viewports].join("+")} | ${a.pagina} | ${a.acao} | ${a.esperado} | ${a.obtido}${dono ? ` | CONHECIDO: ${dono}` : ""}`);
  }
  const conta = (s: Severidade) => lista.filter((a) => a.severidade === s && !ehConhecido(a)).length;
  out(`QA-TABELA ===== total=${lista.length} critica=${conta("critica")} alta=${conta("alta")} media=${conta("media")} baixa=${conta("baixa")} =====`);
  const graves = conta("critica") + conta("alta") + conta("media");
  if (graves > 0 && process.env.QA_FALHAR !== "0") {
    throw new Error(`QA: ${graves} achado(s) de severidade crítica/alta/média (veja QA-TABELA no log).`);
  }
}
