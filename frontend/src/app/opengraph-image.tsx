import { ImageResponse } from "next/og";

export const alt = "Plataforma Sinais — análise de mercado de cripto ao vivo, com honestidade";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function ImagemOg() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          padding: 72,
          background: "linear-gradient(135deg, #07090d 0%, #0c1016 60%, #131922 100%)",
          color: "#e7eaf0",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
          <svg width="72" height="72" viewBox="0 0 32 32">
            <rect width="32" height="32" rx="7" fill="#131922" />
            <path d="M7 21l5-6 4 3 7-9" fill="none" stroke="#d6ad5c" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <div style={{ fontSize: 40, fontWeight: 600, display: "flex" }}>
            Plataforma<span style={{ color: "#d6ad5c", marginLeft: 12 }}>Sinais</span>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ fontSize: 68, fontWeight: 600, lineHeight: 1.1 }}>Leia o mercado com clareza.</div>
          <div style={{ fontSize: 40, color: "#a3acba", marginTop: 16 }}>Sinal só quando houver vantagem comprovada.</div>
        </div>
        <div style={{ fontSize: 26, color: "#687385" }}>Bitcoin e Ethereum ao vivo · gráfico tick a tick · transparência pública</div>
      </div>
    ),
    size,
  );
}
