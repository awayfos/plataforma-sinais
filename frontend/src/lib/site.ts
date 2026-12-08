/** Endereço público do site (lido no build). Metadados, sitemap e Open Graph usam URLs absolutas. */
export const URL_SITE = (process.env.SINAIS_URL_PUBLICA ?? "http://localhost:3000").replace(/\/$/, "");

export const PAGINAS_PUBLICAS = ["/", "/precos", "/transparencia", "/cadastro", "/termos", "/privacidade", "/aviso-de-risco"];
