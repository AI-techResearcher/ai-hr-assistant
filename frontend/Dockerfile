FROM nginx:1.27-alpine

# Static single-page app
COPY src/ /usr/share/nginx/html/
# Reverse-proxy config (serves the SPA + forwards /api to the backend)
COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80
