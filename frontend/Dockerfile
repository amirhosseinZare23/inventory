# Production frontend: build the app with Node, serve it with Nginx.
# Build from the repository root:  docker build -f frontend/Dockerfile -t inventory-web .

FROM node:22-slim AS build
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-fund --no-audit
COPY frontend/ .
RUN npm run build

FROM nginx:stable-alpine
COPY nginx/snippets/ /etc/nginx/snippets/
COPY nginx/prod.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
