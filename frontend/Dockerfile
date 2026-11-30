FROM nginxinc/nginx-unprivileged:mainline-alpine
# Install security fixes released after the base image was built
USER root
RUN apk upgrade --no-cache
USER 101

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY index.html /usr/share/nginx/html/index.html
EXPOSE 8080