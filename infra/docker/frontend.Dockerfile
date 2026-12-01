# syntax=docker/dockerfile:1
# Frontend de produção (Next.js 16, servidor de produção em modo standalone: o mesmo servidor do
# `next start`, só com as dependências usadas). O build roda na plataforma de quem constrói
# (BUILDPLATFORM): o resultado é JavaScript e serve em amd64 e arm64 sem emulação lenta.
FROM --platform=$BUILDPLATFORM node:22-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package.json package-lock.json .npmrc* ./
RUN npm ci --no-audit --no-fund
COPY . .
# Endereço interno da API (rewrite de /api quando o Caddy não estiver na frente) e endereço
# público (metadados, sitemap e Open Graph). Ambos são lidos no build.
ARG SINAIS_API_URL=http://api:8000
ARG SINAIS_URL_PUBLICA=https://localhost
ENV SINAIS_API_URL=$SINAIS_API_URL SINAIS_URL_PUBLICA=$SINAIS_URL_PUBLICA SINAIS_STANDALONE=1
RUN npm run build \
 # Binários nativos opcionais (sharp, para next/image) não servem em outra arquitetura e não
 # são usados: saem da imagem.
 && rm -rf .next/standalone/node_modules/@img .next/standalone/node_modules/sharp

FROM node:22-alpine AS runtime
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
RUN addgroup -S -g 10001 sinais && adduser -S -u 10001 -G sinais sinais
COPY --from=build --chown=sinais:sinais /app/.next/standalone ./
COPY --from=build --chown=sinais:sinais /app/.next/static ./.next/static
COPY --from=build --chown=sinais:sinais /app/public ./public
USER sinais
EXPOSE 3000
HEALTHCHECK --interval=15s --timeout=5s --retries=10 \
  CMD node -e "fetch('http://127.0.0.1:3000/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"
CMD ["node", "server.js"]
