# Labo de bout en bout : reproduit la machine virtuelle de messagerie Postfix
# de l'architecture existante « .cm » (serveur 1 / ESXi), avec le filtre de
# signature accroché en content_filter.
FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN echo "postfix postfix/main_mailer_type select Local only" | debconf-set-selections \
 && echo "postfix postfix/mailname string mail.test.cm" | debconf-set-selections \
 && apt-get update \
 && apt-get install -y --no-install-recommends postfix openssl python3 \
 && rm -rf /var/lib/apt/lists/*

# Deux agents destinataires locaux + l'utilisateur dédié au filtre de signature
RUN useradd -m agent1 && useradd -m agent2 \
 && useradd -r -s /usr/sbin/nologin filtre

COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

EXPOSE 25
ENTRYPOINT ["/entrypoint.sh"]
