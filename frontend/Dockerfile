FROM node:24-bookworm-slim
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ENV API_INTERNAL_URL=http://backend:8000
RUN npm run build
CMD ["npm","run","start"]
