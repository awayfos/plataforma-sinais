"use client";

const ATALHOS: [string, string][] = [
  ["1 – 7", "Tempo gráfico (1m, 5m, 15m, 1h, 4h, 1d, 1w)"],
  ["Shift + Z / E / P / R", "Zonas, estrutura, topos e fundos, regime"],
  ["/ ou Ctrl + K", "Buscar ativo"],
  ["T", "Alternar tema claro/escuro"],
  ["B", "Mostrar ou ocultar o painel direito"],
  ["D", "Mostrar ou ocultar os painéis inferiores"],
  ["F", "Tela cheia do gráfico"],
  ["Alt + T / R / E / H / J / V / C / Z / X / F / N / M / L / S", "Ferramentas de desenho"],
  ["Shift (ao desenhar ou arrastar)", "Prende na horizontal"],
  ["Ctrl (ao desenhar ou arrastar)", "Liga ou desliga o ímã por um momento"],
  ["Delete / Backspace", "Remove o desenho selecionado"],
  ["Duplo clique / botão direito", "Configurações e menu do desenho"],
  ["Ctrl + Z / Ctrl + Y", "Desfazer / refazer desenho"],
  ["Esc", "Voltar ao cursor / fechar"],
];

export function AjudaAtalhos({ aberta, aoFechar }: { aberta: boolean; aoFechar: () => void }) {
  if (!aberta) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onMouseDown={(e) => e.target === e.currentTarget && aoFechar()}>
      <div role="dialog" aria-modal="true" aria-label="Atalhos de teclado" onKeyDown={(e) => e.key === "Escape" && aoFechar()} className="w-full max-w-md rounded-lg border border-borda-forte bg-painel p-4 shadow-2xl">
        <h2 className="mb-3 text-sm font-bold text-texto">Atalhos de teclado</h2>
        <dl className="space-y-1.5 text-[12px]">
          {ATALHOS.map(([k, d]) => (
            <div key={k} className="flex gap-3">
              <dt className="num w-52 shrink-0 text-texto">{k}</dt>
              <dd className="text-suave">{d}</dd>
            </div>
          ))}
        </dl>
        <button type="button" autoFocus onClick={aoFechar} className="mt-4 rounded-md border border-borda-forte px-3 py-1.5 text-xs font-medium text-texto hover:bg-painel-2">
          Fechar
        </button>
      </div>
    </div>
  );
}
