import type { MetadataRoute } from "next";
import { PAGINAS_PUBLICAS, URL_SITE } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  return PAGINAS_PUBLICAS.map((p) => ({
    url: `${URL_SITE}${p}`,
    changeFrequency: p === "/transparencia" ? "daily" : "weekly",
    priority: p === "/" ? 1 : 0.6,
  }));
}
