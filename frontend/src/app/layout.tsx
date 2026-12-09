import type { Metadata, Viewport } from "next";
import { Anton, Inter, JetBrains_Mono } from "next/font/google";
import { Pwa } from "@/components/pwa/Pwa";
import { URL_SITE } from "@/lib/site";
import { SCRIPT_TEMA } from "@/lib/hud/tema";
import "./globals.css";

const sans = Inter({ subsets: ["latin"], weight: ["400", "500", "600", "700", "800"], variable: "--fonte-sans" });
const mono = JetBrains_Mono({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--fonte-mono" });

const marca = Anton({ subsets: ["latin"], weight: "400", variable: "--fonte-marca" });

export const metadata: Metadata = {
  metadataBase: new URL(URL_SITE),
  title: { default: "RAVORA", template: "%s · RAVORA" },
  description: "Leitura de mercado de BTC e ETH ao vivo e educação, para quem opera opções binárias, spot ou futuros. Sinais só quando comprovados.",
  applicationName: "RAVORA",
  appleWebApp: { capable: true, title: "RAVORA", statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false },
  openGraph: { type: "website", locale: "pt_BR", siteName: "RAVORA" },
  twitter: { card: "summary_large_image" },
  manifest: "/manifest.webmanifest",
  icons: {
    icon: [
      { url: "/favicon.svg", type: "image/svg+xml" },
      { url: "/favicon-32x32.png", sizes: "32x32", type: "image/png" },
      { url: "/favicon-16x16.png", sizes: "16x16", type: "image/png" },
    ],
    apple: "/apple-touch-icon.png",
  },
};

export const viewport: Viewport = { themeColor: "#0b0e13", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" className={`${sans.variable} ${mono.variable} ${marca.variable}`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: SCRIPT_TEMA }} />
      </head>
      <body>
        {children}
        <Pwa />
      </body>
    </html>
  );
}
