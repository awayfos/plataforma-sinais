import type { Metadata } from "next";
import { PayoutCorretoras } from "@/components/admin/EditorPayout";

export const metadata: Metadata = { title: "Payout" };

export default function Pagina() {
  return <PayoutCorretoras />;
}
