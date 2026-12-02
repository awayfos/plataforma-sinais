import type { Metadata, Viewport } from "next";
import { IBM_Plex_Sans, JetBrains_Mono } from "next/font/google";
import { Pwa } from "@/components/pwa/Pwa";
import { URL_SITE } from "@/lib/site";
import "./globals.css";

const sans = IBM_Plex_Sans({ subsets: ["latin"], weight: ["400", "500", "600", "700"], variable: "--fonte-sans" });
const mono = JetBrains_Mono({ subsets: ["latin"], weight: ["400", "500", "600"], variable: "--fonte-mono" });

export const metadata: Metadata = {
  metadataBase: new URL(URL_SITE),
  title: { default: "Plataforma Sinais", template: "%s · Plataforma Sinais" },
  description: "Análise de mercado de cripto ao vivo e educação, com sinais só quando comprovados.",
  applicationName: "Plataforma Sinais",
  appleWebApp: { capable: true, title: "Sinais", statusBarStyle: "black-translucent" },
  formatDetection: { telephone: false },
  openGraph: { type: "website", locale: "pt_BR", siteName: "Plataforma Sinais" },
  twitter: { card: "summary_large_image" },
};

export const viewport: Viewport = { themeColor: "#07090d", colorScheme: "dark" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="pt-BR" className={`${sans.variable} ${mono.variable}`}>
      <body>
        {children}
        <Pwa />
      </body>
    </html>
  );
}
