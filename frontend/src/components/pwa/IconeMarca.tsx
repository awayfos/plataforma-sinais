/** O logotipo em JSX puro (para o next/og gerar os PNGs dos ícones e da imagem de compartilhamento). */
export function IconeMarca({ tamanho, margem = 0 }: { tamanho: number; margem?: number }) {
  const interno = tamanho - margem * 2;
  return (
    <div style={{ width: tamanho, height: tamanho, display: "flex", alignItems: "center", justifyContent: "center", background: "#07090d" }}>
      <svg width={interno} height={interno} viewBox="0 0 32 32">
        <rect width="32" height="32" rx="7" fill="#131922" />
        <path d="M7 21l5-6 4 3 7-9" fill="none" stroke="#d6ad5c" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    </div>
  );
}
