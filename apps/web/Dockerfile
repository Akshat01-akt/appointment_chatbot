FROM node:22-alpine

WORKDIR /srv/web
COPY package.json package-lock.json ./
RUN npm ci --no-audit --no-fund

COPY . .
# Both are baked into the build: the /api/v1 proxy target and the public address of the site.
ARG API_URL=http://api:8000
ARG NEXT_PUBLIC_SITE_URL=
RUN API_URL=$API_URL NEXT_PUBLIC_SITE_URL=$NEXT_PUBLIC_SITE_URL npm run build

RUN chown -R node:node .next
USER node
ENV NODE_ENV=production
EXPOSE 3000
CMD ["npx", "next", "start", "-p", "3000"]
