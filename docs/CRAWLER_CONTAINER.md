# Crawler container verification

The crawler image installs the Playwright browser and starts the entrypoint as
root. The entrypoint installs the egress rules, then runs the crawler as the
unprivileged `crawler` user via `gosu`. `NET_ADMIN` is required for this setup.

Run these commands from the repository root.

## Checks

### a) Public crawl succeeds

```powershell
docker compose run --rm crawler python -m app.crawler https://example.com
```

Expected result: the command exits successfully and prints JSON with a
`page_count` of at least `1`, the final URL, and an empty `errors` list.

### b) Link-local metadata address is refused

```powershell
docker compose run --rm crawler python -m app.crawler http://169.254.169.254
```

Expected result: the command exits non-zero and the JSON `errors` list reports
the refused crawl.

### c) Docker host gateway is refused

```powershell
docker compose run --rm crawler python -m app.crawler http://host.docker.internal
```

Expected result: the command exits non-zero and the JSON `errors` list reports
the refused crawl. Docker Desktop commonly resolves `host.docker.internal` to
`192.168.65.2`; Linux's host-gateway is commonly in `172.16.0.0/12`. Both are
covered by the IPv4 reject rules.

### d) The network block applies to the crawler user

```powershell
docker compose run --rm crawler python -c "import urllib.request as u; u.urlopen('http://169.254.169.254', timeout=5)"
```

Expected result: the Python command fails with a connection or URL error. This
check runs as `crawler`, proving the restriction is enforced at the container
network layer and is not only an application-level URL validation rule.

### e) Database access is not required

The crawler does not need access to the `db` service. The `172.16.0.0/12`
network reject rule intentionally prevents the crawler from reaching that
service, even though the services share a Docker network.

## Protection layers

The crawler application validates URL schemes and records crawl failures. The
container entrypoint is the network-level control: it permits loopback,
established connections, and Docker DNS, then rejects private, link-local,
carrier-grade NAT, loopback, and unspecified IPv4 destinations plus private,
link-local, and loopback IPv6 destinations. The network-level control remains
in force for arbitrary processes run as the `crawler` user.

## PR notes

- App-level: URL parsing, HTTP failure handling, crawl limits, and JSON error
  reporting in `app.crawler`.
- Network-level: the root entrypoint's `iptables` and `ip6tables` rules, before
  `gosu` starts the crawler process.
- The `iptables` package is intentionally retained in the image because the
  entrypoint uses both `iptables` and `ip6tables`; removing it would make the
  fail-closed setup unusable.
