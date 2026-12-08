/** Esqueleto de carregamento (sem animação se o usuário pede menos movimento; ver globals.css). */
export function Esqueleto({ className = "", rotulo }: { className?: string; rotulo?: string }) {
  return (
    <div role={rotulo ? "status" : undefined} aria-label={rotulo} aria-busy={rotulo ? true : undefined} className={`animate-pulse rounded bg-painel-2 ${className}`}>
      {rotulo && <span className="sr-only">{rotulo}</span>}
    </div>
  );
}

export function EsqueletoPainel({ linhas = 4 }: { linhas?: number }) {
  return (
    <div className="space-y-2.5 py-1" role="status" aria-label="Carregando">
      <span className="sr-only">Carregando…</span>
      {Array.from({ length: linhas }, (_, i) => (
        <Esqueleto key={i} className="h-4" />
      ))}
    </div>
  );
}
