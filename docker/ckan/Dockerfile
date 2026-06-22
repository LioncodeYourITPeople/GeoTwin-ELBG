# Official CKAN images are amd64-only; use emulation on Apple Silicon (Colima/Docker Desktop).
FROM --platform=linux/amd64 ckan/ckan-base:2.10

USER root

RUN pip install --no-cache-dir \
    'git+https://github.com/ckan/ckanext-dcat.git@v2.4.3#egg=ckanext-dcat' \
    ckanext-envvars

COPY docker/ckan/prerun.py /srv/app/prerun.py
COPY docker/ckan/start_ckan.sh /srv/app/start_ckan.sh
RUN chmod +x /srv/app/start_ckan.sh \
    && chown -R ckan:ckan /srv/app/ckan.ini /srv/app/prerun.py /srv/app/start_ckan.sh \
    && chown -R ckan:ckan /srv/app/src/ckan/ckan/public \
    && mkdir -p /var/lib/ckan/storage \
    && chown -R ckan:ckan /var/lib/ckan

USER ckan

CMD ["/srv/app/start_ckan.sh"]
