/** Marca RAVORA: logotipo (SVG do cliente) + nome em Anton. `compacta` mostra só o logotipo. */
export function Marca({ compacta = false, className = "" }: { compacta?: boolean; className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/ravora-logo.svg" alt={compacta ? "RAVORA" : ""} width={28} height={28} data-testid="logo-ravora" className="size-7 shrink-0" />
      {!compacta && <span className="font-marca text-lg leading-none tracking-wide text-texto">RAVORA</span>}
    </span>
  );
}
