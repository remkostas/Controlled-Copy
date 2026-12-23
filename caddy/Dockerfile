# Caddy, compiled from the hash-locked modules in go.mod and go.sum with the newest Go patch
# release, on the official image (its config paths, volumes and CA certificates stay the same).
FROM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY main.go ./
RUN CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /caddy .

FROM caddy:2.11
COPY --from=build /caddy /usr/bin/caddy
# Alpine security updates published since the base image was built.
RUN apk upgrade --no-cache
