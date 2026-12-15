# Deploy on a VPS with Traefik

Use this option when a third-party service needs a public HTTPS callback. The included [Compose file](../docker-compose.yml) connects to an existing Traefik instance. It runs one inspector process and publishes no host ports.

## Prerequisites

- Docker Engine and the Compose plugin on the VPS.
- A DNS record pointing your hostname at the VPS.
- Traefik with its Docker provider, entry points `web` and `websecure`, and a certificate resolver named `letsencrypt`. Adapt the labels if your names differ.
- An external Docker network named `traefik-public`, shared with Traefik. If missing, run `docker network create traefik-public` and attach Traefik to it.

## Configure and start

In the repository root on the VPS, create a private `.env` file. Set `DOMAIN` to the hostname alone. For example, on a fresh installation with OpenSSL, run the following once. The check protects an existing configuration.

```bash
if [ ! -e .env ]; then
  (umask 077
   printf 'DOMAIN=hooks.example.com\nINSPECTOR_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .env)
fi
```

Edit `.env` to replace `hooks.example.com` with your hostname. Store the generated password in a password manager. The username is `inspector`. Keep the file private and out of Git. Compose requires both variables. A direct Python launch reads the process environment and does not automatically load this file.

```bash
docker compose config --quiet
docker compose up -d --build
docker compose ps
```

Traefik redirects HTTP to HTTPS. Configure senders with the final HTTPS URL so request data goes over TLS from the first connection.

## Verify

Replace the hostname in the following commands. The first request should return **401**. The second prompts for the viewer password and should return **200**. The third delivers a public test event without viewer credentials.

```bash
curl -i https://hooks.example.com/
curl -u inspector -i https://hooks.example.com/
curl -i https://hooks.example.com/hook/demo \
  -H 'Content-Type: application/json' \
  -d '{"event":"deployment.test"}'
```

Open the HTTPS site, sign in and check for **Live** and the test request. If the viewer loads but keeps reconnecting, check that the proxy preserves the original Host and forwards WebSocket upgrades and authentication to `/ws`. The client address may show the proxy address.

## Access and retention

HTTP Basic authentication protects the page, the WebSocket stream and history deletion. All signed-in viewers share the same history. Webhook delivery stays public, so anyone who knows the address can submit events and displace older requests. Use synthetic data, review proxy logging, and consider rate limiting at the proxy. The inspector does not verify sender signatures.

The app masks [selected field names](api.md#data-handling). It displays paths and full body text. The application container disables Uvicorn access logs. Other infrastructure can still record URLs.

## Update or stop

After updating the checkout or changing the password, run `docker compose up -d --build`. Use `docker compose logs --tail 50 webhook-inspector` to inspect startup errors. Run `docker compose down` to remove the inspector container. The external network remains available. Replacing or stopping the process loses its history.
