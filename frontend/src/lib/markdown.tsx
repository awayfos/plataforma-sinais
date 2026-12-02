// Markdown das aulas: um subconjunto pequeno e seguro (sem HTML, sem dangerouslySetInnerHTML).
// Suporta: ## e ###, parágrafos, listas (- e 1.), citações (>), tabelas (| a | b |), **negrito**,
// *itálico*, `código` e a diretiva de figura [[figura:id]] numa linha própria.
import { Fragment, type ReactNode } from "react";

export type Bloco =
  | { tipo: "h2" | "h3" | "p" | "citacao"; texto: string }
  | { tipo: "ul" | "ol"; itens: string[] }
  | { tipo: "tabela"; cabecalho: string[]; linhas: string[][] }
  | { tipo: "figura"; id: string };

const FIGURA = /^\[\[figura:([a-z0-9-]+)\]\]$/;

function celulas(linha: string): string[] {
  return linha
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((c) => c.trim());
}

export function analisarMarkdown(texto: string): Bloco[] {
  const linhas = texto.replace(/\r\n/g, "\n").split("\n");
  const blocos: Bloco[] = [];
  let i = 0;
  while (i < linhas.length) {
    const linha = linhas[i]!.trimEnd();
    const t = linha.trim();
    if (!t) {
      i++;
      continue;
    }
    const fig = FIGURA.exec(t);
    if (fig) {
      blocos.push({ tipo: "figura", id: fig[1]! });
      i++;
    } else if (t.startsWith("### ")) {
      blocos.push({ tipo: "h3", texto: t.slice(4) });
      i++;
    } else if (t.startsWith("## ")) {
      blocos.push({ tipo: "h2", texto: t.slice(3) });
      i++;
    } else if (t.startsWith("- ")) {
      const itens: string[] = [];
      while (i < linhas.length && linhas[i]!.trim().startsWith("- ")) itens.push(linhas[i++]!.trim().slice(2));
      blocos.push({ tipo: "ul", itens });
    } else if (/^\d+\.\s/.test(t)) {
      const itens: string[] = [];
      while (i < linhas.length && /^\d+\.\s/.test(linhas[i]!.trim())) itens.push(linhas[i++]!.trim().replace(/^\d+\.\s/, ""));
      blocos.push({ tipo: "ol", itens });
    } else if (t.startsWith(">")) {
      const partes: string[] = [];
      while (i < linhas.length && linhas[i]!.trim().startsWith(">")) partes.push(linhas[i++]!.trim().replace(/^>\s?/, ""));
      blocos.push({ tipo: "citacao", texto: partes.join(" ") });
    } else if (t.startsWith("|")) {
      const tabela: string[] = [];
      while (i < linhas.length && linhas[i]!.trim().startsWith("|")) tabela.push(linhas[i++]!.trim());
      const [cab, , ...resto] = tabela;
      blocos.push({ tipo: "tabela", cabecalho: celulas(cab ?? ""), linhas: resto.map(celulas) });
    } else {
      const partes: string[] = [];
      while (i < linhas.length) {
        const l = linhas[i]!.trim();
        if (!l || l.startsWith("#") || l.startsWith("- ") || l.startsWith(">") || l.startsWith("|") || FIGURA.test(l) || /^\d+\.\s/.test(l)) break;
        partes.push(l);
        i++;
      }
      blocos.push({ tipo: "p", texto: partes.join(" ") });
    }
  }
  return blocos;
}

const INLINE = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|`[^`]+`)/g;

export function Inline({ texto }: { texto: string }) {
  const partes = texto.split(INLINE).filter((p) => p !== "");
  return (
    <>
      {partes.map((p, k) => {
        if (p.startsWith("**") && p.endsWith("**") && p.length > 4) return <strong key={k} className="font-semibold text-texto">{p.slice(2, -2)}</strong>;
        if (p.startsWith("`") && p.endsWith("`") && p.length > 2) return <code key={k} className="num rounded bg-painel-2 px-1 text-[0.9em]">{p.slice(1, -1)}</code>;
        if (p.startsWith("*") && p.endsWith("*") && p.length > 2) return <em key={k}>{p.slice(1, -1)}</em>;
        return <Fragment key={k}>{p}</Fragment>;
      })}
    </>
  );
}

export function ancora(texto: string): string {
  return texto
    .toLowerCase()
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

export function Markdown({ texto, figura }: { texto: string; figura: (id: string) => ReactNode }) {
  const blocos = analisarMarkdown(texto);
  return (
    <div className="space-y-4 text-[15px] leading-relaxed text-suave">
      {blocos.map((b, k) => {
        switch (b.tipo) {
          case "h2":
            return (
              <h2 key={k} id={ancora(b.texto)} className="pt-4 text-lg font-semibold text-texto">
                <Inline texto={b.texto} />
              </h2>
            );
          case "h3":
            return (
              <h3 key={k} id={ancora(b.texto)} className="pt-2 text-base font-semibold text-texto">
                <Inline texto={b.texto} />
              </h3>
            );
          case "p":
            return (
              <p key={k}>
                <Inline texto={b.texto} />
              </p>
            );
          case "citacao":
            return (
              <blockquote key={k} className="border-l-2 border-ouro/60 bg-ouro/5 px-4 py-2 text-texto">
                <Inline texto={b.texto} />
              </blockquote>
            );
          case "ul":
          case "ol": {
            const Lista = b.tipo === "ul" ? "ul" : "ol";
            return (
              <Lista key={k} className={`space-y-1.5 pl-5 ${b.tipo === "ul" ? "list-disc" : "list-decimal"} marker:text-apagado`}>
                {b.itens.map((item, j) => (
                  <li key={j}>
                    <Inline texto={item} />
                  </li>
                ))}
              </Lista>
            );
          }
          case "tabela":
            return (
              <div key={k} className="overflow-x-auto">
                <table className="w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-borda-forte text-[11px] tracking-wider text-apagado uppercase">
                      {b.cabecalho.map((c, j) => (
                        <th key={j} className="px-3 py-2 font-semibold">
                          <Inline texto={c} />
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {b.linhas.map((linha, j) => (
                      <tr key={j} className="border-b border-borda/60">
                        {linha.map((c, m) => (
                          <td key={m} className="num px-3 py-1.5 text-texto">
                            <Inline texto={c} />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
          case "figura":
            return <Fragment key={k}>{figura(b.id)}</Fragment>;
          default:
            return null;
        }
      })}
    </div>
  );
}
