# frontend/Dockerfile
FROM node:18-slim
WORKDIR /app
COPY package.json .
RUN npm install --production
COPY server.js .
COPY public/ ./public/
# Cloud Run injects PORT
CMD node server.js
