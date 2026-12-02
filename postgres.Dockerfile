FROM postgres:17-alpine

# The upstream entrypoint uses gosu only to re-exec itself as the postgres user.
# Alpine's su-exec provides this interface without the bundled Go runtime.
RUN apk upgrade --no-cache \
    && apk add --no-cache su-exec \
    && rm /usr/local/bin/gosu
RUN ln -s "$(command -v su-exec)" /usr/local/bin/gosu
