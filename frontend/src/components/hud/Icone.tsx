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
  reta: "M2 20L22 4M2 21a1 1 0 102 0 1 1 0 00-2 0M20 4a1 1 0 102 0 1 1 0 00-2 0M8 14l2 1.5M14 9.5l2 1.5",
  vertical: "M12 3v18",
  canal: "M3 17L19 7M3 11L19 1M3 23L19 13",
  retangulo: "M5 7h14v10H5zM3 5h4v4H3zM17 15h4v4h-4z",
  fib: "M3 5h18M3 9h18M3 13h18M3 19h18M5 19L19 5",
  texto: "M5 6h14M12 6v13M9 19h6",
  regua: "M3 15L15 3l6 6L9 21zM8 10l2 2M11 7l2 2M5 13l2 2",
  long: "M4 5h16v7H4zM4 12v7h16v-7M8 9l3 3",
  short: "M4 5h16v7H4zM4 12v7h16v-7M8 15l3-3",
  olho: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z",
  olhoOculto: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM4 4l16 16",
  cadeado: "M6 11h12v9H6zM8 11V8a4 4 0 018 0v3",
  cadeadoAberto: "M6 11h12v9H6zM8 11V8a4 4 0 017.5-2",
  copiar: "M9 9h11v11H9zM5 15V4h11",
  engrenagem: "M12 9a3 3 0 100 6 3 3 0 000-6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
  objetos: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5M3 17l9 5 9-5",
  extEsq: "M3 12h18M3 12l4-3M3 12l4 3",
  extDir: "M3 12h18M21 12l-4-3M21 12l-4 3",
  cima: "M6 15l6-6 6 6",
  baixo: "M6 9l6 6 6-6",
  maximizar: "M5 5h14v14H5z",
  minimizar: "M5 12h14",
  mais: "M12 5v14M5 12h14",
} as const;

export type NomeIcone = keyof typeof CAMINHOS;

export function Icone({ nome, tamanho = 18 }: { nome: NomeIcone; tamanho?: number }) {
  return (
    <svg width={tamanho} height={tamanho} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d={CAMINHOS[nome]} />
    </svg>
  );
}
