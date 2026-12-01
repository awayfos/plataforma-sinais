import type { Metadata } from "next";
import { FerramentasLgpd } from "@/components/admin/FerramentasLgpd";

export const metadata: Metadata = { title: "LGPD" };

export default function Pagina() {
  return <FerramentasLgpd />;
}
