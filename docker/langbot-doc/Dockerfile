FROM node:24-alpine AS build

ARG NPM_REGISTRY_URL=https://registry.npmjs.org/
WORKDIR /docs
COPY docs/package.json docs/package-lock.json ./
RUN npm ci --registry "${NPM_REGISTRY_URL}"
COPY docs/ ./
# In-page links stay on the host that served the page, under /docs.
ENV DOCS_LINK_ORIGIN=
RUN npm run build

FROM nginx:1.27-alpine
COPY docker/langbot-doc/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /docs/dist/public /usr/share/nginx/html/docs
EXPOSE 8080
CMD ["nginx", "-g", "daemon off;"]
