import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    name: "Plataforma Sinais",
    short_name: "Sinais",
    description: "Análise de mercado de cripto ao vivo, com honestidade.",
    lang: "pt-BR",
    start_url: "/terminal",
    scope: "/",
    display: "standalone",
    orientation: "any",
    background_color: "#07090d",
    theme_color: "#07090d",
    icons: [
      { src: "/icones/192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icones/512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icones/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
