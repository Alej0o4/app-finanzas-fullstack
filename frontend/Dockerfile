FROM node:22-alpine AS base
RUN corepack enable && corepack prepare pnpm@9 --activate

# Se instala y se construye en la misma etapa: copiar `node_modules` a otra costaba ~6 s por build sin caché
# (Fase 50). La imagen final no cambia: `runner` solo copia el resultado.
FROM base AS builder
WORKDIR /app
COPY package.json pnpm-lock.yaml .npmrc ./
RUN pnpm install --frozen-lockfile
COPY . .
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_GOOGLE_CLIENT_ID
ENV NEXT_PUBLIC_GOOGLE_CLIENT_ID=$NEXT_PUBLIC_GOOGLE_CLIENT_ID
ARG NEXT_PUBLIC_EMAIL_FLOWS_ENABLED=false
ENV NEXT_PUBLIC_EMAIL_FLOWS_ENABLED=$NEXT_PUBLIC_EMAIL_FLOWS_ENABLED
RUN pnpm build

FROM base AS runner
WORKDIR /app
ENV NODE_ENV=production
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static
COPY --from=builder /app/public ./public

EXPOSE 3000
ENV PORT=3000
CMD ["node", "server.js"]
