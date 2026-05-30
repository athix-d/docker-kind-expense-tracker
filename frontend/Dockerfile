FROM node:20-alpine

WORKDIR /app

COPY package*.json ./
RUN npm ci --omit=dev

COPY . .

EXPOSE 3000

ENV PORT=3000
ENV API_URL=http://backend:8000

CMD ["node", "server.js"]
