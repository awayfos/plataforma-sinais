import { ImageResponse } from "next/og";
import { IconeMarca } from "@/components/pwa/IconeMarca";

export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(<IconeMarca tamanho={180} margem={10} />, size);
}
