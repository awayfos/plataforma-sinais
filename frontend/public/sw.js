// Service worker da Plataforma Sinais: só o necessário para instalar como app e ter uma página
// "sem conexão". NUNCA guarda respostas da /api (dados da conta, preços, sinais): elas vão sempre
// direto para a rede. Arquivos estáticos versionados do Next (/_next/static) ficam em cache.
const VERSAO = "sinais-v1";
const OFFLINE = "/offline.html";
const PRECACHE = [OFFLINE, "/icones/192.png"];

self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(VERSAO).then((c) => c.addAll(PRECACHE)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches
      .keys()
      .then((nomes) => Promise.all(nomes.filter((n) => n !== VERSAO).map((n) => caches.delete(n))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (evento) => {
  const req = evento.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return; // sempre rede, nunca cache
  if (url.pathname.startsWith("/_next/static/")) {
    evento.respondWith(
      caches.open(VERSAO).then((c) =>
        c.match(req).then(
          (achado) =>
            achado ||
            fetch(req).then((r) => {
              if (r.ok) c.put(req, r.clone());
              return r;
            }),
        ),
      ),
    );
    return;
  }
  if (req.mode === "navigate") {
    evento.respondWith(fetch(req).catch(() => caches.match(OFFLINE)));
  }
});
