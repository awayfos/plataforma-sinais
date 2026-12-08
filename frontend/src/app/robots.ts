import type { MetadataRoute } from "next";
import { URL_SITE } from "@/lib/site";

export default function robots(): MetadataRoute.Robots {
  return {
    rules: {
      userAgent: "*",
      allow: "/",
      disallow: ["/api/", "/terminal", "/historico", "/perfil", "/admin", "/checkout", "/minha-assinatura", "/assinatura"],
    },
    sitemap: `${URL_SITE}/sitemap.xml`,
  };
}
