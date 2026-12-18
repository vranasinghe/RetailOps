# Disposable smoke project only. The data tmpfs must be owned by uid 70.
FROM postgres:18-alpine@sha256:8b91ad9fee480dd9c050dd82285299bd6922db2a7cf19afb00fdb936ec561ce5
# Start unprivileged so the entrypoint never needs its root-only user switcher.
RUN apk upgrade --no-cache && test "$(id -u postgres)" = 70 && rm /usr/local/bin/gosu
USER 70
