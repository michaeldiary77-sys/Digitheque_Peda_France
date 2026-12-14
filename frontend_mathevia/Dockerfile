# Front AutoPed : build Vite, puis Caddy sert le site et relaie /api vers le backend
# (même origine pour le navigateur, donc cookie de session HttpOnly sans CORS).
FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM caddy:2-alpine
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/dist /srv
# Caddy lit PORT (fourni par Railway) et BACKEND_URL (adresse privée du backend).
ENV PORT=8080
EXPOSE 8080
