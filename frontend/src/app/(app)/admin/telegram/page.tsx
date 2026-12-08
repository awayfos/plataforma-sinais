import type { Metadata } from "next";
import { PainelTelegram } from "@/components/admin/PainelTelegram";

export const metadata: Metadata = { title: "Telegram" };

export default function Pagina() {
  return <PainelTelegram />;
}
