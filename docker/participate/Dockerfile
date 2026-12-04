# Pinned Decidim app. EU LDT Participate has no published image of its own.
# The initializer adds Nestos and Sandanski OpenID Connect sign-in.
ARG DECIDIM_VERSION=0.30.5
FROM ghcr.io/decidim/decidim:${DECIDIM_VERSION}

USER root

COPY geotwin_oidc.rb /tmp/geotwin_oidc.rb

RUN mkdir -p /opt/participate \
    && if [ -f /code/config/secrets.yml ]; then appdir=/code; \
       elif [ -f /app/config/secrets.yml ]; then appdir=/app; \
       else appdir="$(dirname "$(dirname "$(find / -path '*/config/secrets.yml' -print -quit)")")"; \
       fi \
    && test -f "${appdir}/Gemfile" \
    && printf '%s\n' "${appdir}" > /etc/participate-appdir \
    && owner="$(stat -c '%u:%g' "${appdir}/Gemfile")" \
    && cd "${appdir}" \
    && bundle config set --local frozen false \
    && printf '\ngem "omniauth_openid_connect"\n' >> Gemfile \
    && bundle install \
    && cp /tmp/geotwin_oidc.rb config/initializers/00_geotwin_oidc.rb \
    && chown -R "${owner}" "${appdir}" /opt/participate

COPY ensure_organization.rb /opt/participate/ensure_organization.rb
COPY entrypoint.sh /usr/local/bin/participate-entrypoint
RUN chmod +x /usr/local/bin/participate-entrypoint

ENTRYPOINT ["/usr/local/bin/participate-entrypoint"]
CMD ["bundle", "exec", "rails", "server", "-b", "0.0.0.0", "-p", "3000"]
