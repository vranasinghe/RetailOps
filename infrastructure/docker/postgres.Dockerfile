# Disposable smoke project only. The data tmpfs must be owned by uid 70.
FROM postgres:19-alpine@sha256:6b82e2d3451fb17269ec8993e3aaad8e02f8d729c8c207a0a3cb83a3e938b6b8
# Start unprivileged so the entrypoint never needs its root-only user switcher.
RUN apk upgrade --no-cache && test "$(id -u postgres)" = 70 && rm /usr/local/bin/gosu
USER 70
