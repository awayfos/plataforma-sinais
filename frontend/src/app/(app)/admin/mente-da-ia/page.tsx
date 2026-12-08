import type { Metadata } from "next";
import { MenteDaIA } from "@/components/admin/MenteDaIA";

export const metadata: Metadata = { title: "Mente da IA" };

export default function PaginaMenteDaIA() {
  return <MenteDaIA />;
}
