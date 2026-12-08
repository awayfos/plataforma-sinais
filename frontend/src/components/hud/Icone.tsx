const CAMINHOS = {
  busca: "M11 5a6 6 0 100 12 6 6 0 000-12zM20 20l-4-4",
  sino: "M6 16V11a6 6 0 0112 0v5l2 2H4zM10 21h4",
  camera: "M3 9a2 2 0 012-2h2l2-3h6l2 3h2a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2zM12 10a3.5 3.5 0 100 7 3.5 3.5 0 000-7z",
  tela: "M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5",
  cursor: "M5 3l14 8-6 2-2 6z",
  tendencia: "M4 20L20 4M3 20.5a1.5 1.5 0 103 0 1.5 1.5 0 00-3 0M18 4a1.5 1.5 0 103 0 1.5 1.5 0 00-3 0",
  raio: "M4 18L18 6M14 6h4v4",
  horizontal: "M3 12h18",
  raioH: "M4 12h16M16 8l4 4-4 4",
  zona: "M4 6h16v12H4z",
  desfazer: "M9 7L4 12l5 5M4 12h10a6 6 0 010 12",
  refazer: "M15 7l5 5-5 5M20 12H10a6 6 0 000 12",
  ima: "M6 4v8a6 6 0 0012 0V4h-4v8a2 2 0 01-4 0V4z",
  lixeira: "M5 7h14M10 7V4h4v3M7 7l1 13h8l1-13",
  painel: "M3 5h18v14H3zM15 5v14",
  doca: "M3 5h18v14H3zM3 14h18",
  sol: "M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M5 19l1.5-1.5M17.5 6.5L19 5",
  lua: "M20 14A8 8 0 0110 4a8 8 0 1010 10z",
  estrela: "M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z",
  seta: "M6 9l6 6 6-6",
  fechar: "M6 6l12 12M18 6L6 18",
  menu: "M4 7h16M4 12h16M4 17h16",
} as const;

export type NomeIcone = keyof typeof CAMINHOS;

export function Icone({ nome, tamanho = 18 }: { nome: NomeIcone; tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={CAMINHOS[nome]} />
    </svg>
  );
}
