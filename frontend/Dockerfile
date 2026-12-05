FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --no-audit --no-fund
COPY . .
ENV BACKEND_URL=http://backend:8000
RUN npm run build
EXPOSE 3000
RUN chown -R node:node /app
USER node
CMD ["npm","run","start"]
