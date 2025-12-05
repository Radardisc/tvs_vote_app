# Deployment Technical Notes

## Architecture Overview

```
                         Internet
                            │
                            ▼
┌───────────────────────────────────────────────────────────┐
│                        Server                             │
├───────────────────────────────────────────────────────────┤
│                                                           │
│   ┌─────────────────────────────────────────────────┐    │
│   │              Traefik (:443)                      │    │
│   │   Wildcard cert: *.votes.votesys.io             │    │
│   └─────────────────────┬───────────────────────────┘    │
│                         │                                 │
│   ┌─────────┬───────────┼───────────┬─────────┐          │
│   ▼         ▼           ▼           ▼         ▼          │
│ votesys   api.       auth.    *.votes.     internal      │
│  .io    votesys.   votesys.   votesys.    services       │
│          io          io         io                        │
│   │         │           │           │                     │
│   ▼         ▼           ▼           ▼                     │
│ ┌────┐  ┌───────┐  ┌────────┐  ┌─────────────────────┐   │
│ │React│ │FastAPI│  │Keycloak│  │ TVS Nodes (×10)     │   │
│ └────┘  └───┬───┘  └────────┘  │ usa, japan, india,  │   │
│             │                   │ brazil, uk, indo,   │   │
│             │                   │ turkey, saudi,      │   │
│             ▼                   │ mexico, france      │   │
│        ┌─────────┐             └─────────────────────┘   │
│        │Postgres │                                        │
│        └─────────┘                                        │
│                                                           │
└───────────────────────────────────────────────────────────┘
```

## Subdomains

| Service | Subdomain |
|---------|-----------|
| React frontend | `votesys.io` |
| FastAPI backend | `api.votesys.io` |
| Keycloak auth | `auth.votesys.io` |
| TVS nodes | `{country}.votes.votesys.io` |

Country codes: `usa`, `japan`, `india`, `brazil`, `uk`, `indonesia`, `turkey`, `saudi`, `mexico`, `france`

---

## Traefik (Reverse Proxy)

### What It Does

- Sits on ports 80/443, receives all traffic
- Routes requests to correct container based on hostname
- Handles SSL/TLS termination
- Auto-discovers services via Docker labels

### How Routing Works

```
Request: https://api.votesys.io/votes
    │
    ▼
Traefik checks labels → finds "Host(`api.votesys.io`)" → forwards to FastAPI :8000
```

### Key Concepts

| Concept | Description |
|---------|-------------|
| **Entrypoint** | Port Traefik listens on (80, 443) |
| **Router** | Rule matching incoming requests |
| **Service** | Container/port to forward to |
| **Middleware** | Request transformation (rate limit, auth, redirect) |

---

## SSL Certificates (Let's Encrypt)

### Challenge Types

| Type | Use Case | Requirement |
|------|----------|-------------|
| **HTTP-01** | Individual certs per domain | Port 80 open, DNS pointing to server |
| **DNS-01** | Wildcard certs (`*.votes.votesys.io`) | DNS provider API access |

### Wildcard Certificate

Required for `*.votes.votesys.io` pattern. Needs DNS-01 challenge.

**Recommended:** Use Cloudflare for DNS (free, best Traefik support)

```
Namecheap (registrar) → owns votesys.io
         ↓
    Change nameservers to Cloudflare
         ↓
Cloudflare (DNS) → manages records + API
         ↓
    Traefik uses Cloudflare API for DNS-01
```

### Cloudflare Setup

1. Add domain to Cloudflare (free)
2. Change nameservers at Namecheap to Cloudflare's
3. Get API token: Profile → API Tokens → Create Token
4. Add token to Traefik environment

---

## DNS Configuration

```
# A records pointing to server IP
votesys.io              A    → <server-ip>
api.votesys.io          A    → <server-ip>
auth.votesys.io         A    → <server-ip>

# Wildcard for all country TVS nodes
*.votes.votesys.io      A    → <server-ip>
```

The wildcard DNS record covers all country subdomains automatically.

---

## Docker Compose Configuration

### Complete Example

```yaml
version: "3.8"

services:
  # ===================
  # TRAEFIK (proxy)
  # ===================
  traefik:
    image: traefik:v3.0
    environment:
      - CF_DNS_API_TOKEN=${CLOUDFLARE_API_TOKEN}
    command:
      # Docker provider
      - "--providers.docker=true"
      - "--providers.docker.exposedbydefault=false"
      # Entrypoints
      - "--entrypoints.web.address=:80"
      - "--entrypoints.websecure.address=:443"
      # HTTP to HTTPS redirect
      - "--entrypoints.web.http.redirections.entrypoint.to=websecure"
      - "--entrypoints.web.http.redirections.entrypoint.scheme=https"
      # SSL via Cloudflare DNS challenge
      - "--certificatesresolvers.letsencrypt.acme.dnschallenge=true"
      - "--certificatesresolvers.letsencrypt.acme.dnschallenge.provider=cloudflare"
      - "--certificatesresolvers.letsencrypt.acme.email=${ACME_EMAIL}"
      - "--certificatesresolvers.letsencrypt.acme.storage=/letsencrypt/acme.json"
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - "/var/run/docker.sock:/var/run/docker.sock:ro"
      - "./letsencrypt:/letsencrypt"
    restart: unless-stopped

  # ===================
  # CORE SERVICES
  # ===================

  frontend:
    build: ./frontend_react
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.frontend.rule=Host(`votesys.io`)"
      - "traefik.http.routers.frontend.entrypoints=websecure"
      - "traefik.http.routers.frontend.tls.certresolver=letsencrypt"
      - "traefik.http.services.frontend.loadbalancer.server.port=3000"
    restart: unless-stopped

  backend:
    build: ./backend_py
    environment:
      - DATABASE_URL=postgresql://postgres:${POSTGRES_PASSWORD}@postgres:5432/votesys
      - KEYCLOAK_URL=https://auth.votesys.io
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.backend.rule=Host(`api.votesys.io`)"
      - "traefik.http.routers.backend.entrypoints=websecure"
      - "traefik.http.routers.backend.tls.certresolver=letsencrypt"
      - "traefik.http.services.backend.loadbalancer.server.port=8000"
    depends_on:
      - postgres
    restart: unless-stopped

  keycloak:
    image: quay.io/keycloak/keycloak:latest
    command: start --hostname=auth.votesys.io --proxy=edge
    environment:
      - KEYCLOAK_ADMIN=admin
      - KEYCLOAK_ADMIN_PASSWORD=${KEYCLOAK_ADMIN_PASSWORD}
      - KC_DB=postgres
      - KC_DB_URL=jdbc:postgresql://postgres:5432/keycloak
      - KC_DB_USERNAME=postgres
      - KC_DB_PASSWORD=${POSTGRES_PASSWORD}
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.keycloak.rule=Host(`auth.votesys.io`)"
      - "traefik.http.routers.keycloak.entrypoints=websecure"
      - "traefik.http.routers.keycloak.tls.certresolver=letsencrypt"
      - "traefik.http.services.keycloak.loadbalancer.server.port=8080"
    depends_on:
      - postgres
    restart: unless-stopped

  postgres:
    image: postgres:15
    environment:
      - POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
      - POSTGRES_MULTIPLE_DATABASES=votesys,keycloak
    volumes:
      - postgres_data:/var/lib/postgresql/data
    # No traefik labels = not exposed to internet
    restart: unless-stopped

  # ===================
  # TVS NODES (10 countries)
  # ===================

  tvs-usa:
    build: ./tvs
    environment:
      - COUNTRY_CODE=usa
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-usa.rule=Host(`usa.votes.votesys.io`)"
      - "traefik.http.routers.tvs-usa.entrypoints=websecure"
      - "traefik.http.routers.tvs-usa.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-usa.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-japan:
    build: ./tvs
    environment:
      - COUNTRY_CODE=japan
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-japan.rule=Host(`japan.votes.votesys.io`)"
      - "traefik.http.routers.tvs-japan.entrypoints=websecure"
      - "traefik.http.routers.tvs-japan.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-japan.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-india:
    build: ./tvs
    environment:
      - COUNTRY_CODE=india
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-india.rule=Host(`india.votes.votesys.io`)"
      - "traefik.http.routers.tvs-india.entrypoints=websecure"
      - "traefik.http.routers.tvs-india.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-india.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-brazil:
    build: ./tvs
    environment:
      - COUNTRY_CODE=brazil
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-brazil.rule=Host(`brazil.votes.votesys.io`)"
      - "traefik.http.routers.tvs-brazil.entrypoints=websecure"
      - "traefik.http.routers.tvs-brazil.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-brazil.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-uk:
    build: ./tvs
    environment:
      - COUNTRY_CODE=uk
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-uk.rule=Host(`uk.votes.votesys.io`)"
      - "traefik.http.routers.tvs-uk.entrypoints=websecure"
      - "traefik.http.routers.tvs-uk.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-uk.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-indonesia:
    build: ./tvs
    environment:
      - COUNTRY_CODE=indonesia
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-indonesia.rule=Host(`indonesia.votes.votesys.io`)"
      - "traefik.http.routers.tvs-indonesia.entrypoints=websecure"
      - "traefik.http.routers.tvs-indonesia.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-indonesia.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-turkey:
    build: ./tvs
    environment:
      - COUNTRY_CODE=turkey
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-turkey.rule=Host(`turkey.votes.votesys.io`)"
      - "traefik.http.routers.tvs-turkey.entrypoints=websecure"
      - "traefik.http.routers.tvs-turkey.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-turkey.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-saudi:
    build: ./tvs
    environment:
      - COUNTRY_CODE=saudi
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-saudi.rule=Host(`saudi.votes.votesys.io`)"
      - "traefik.http.routers.tvs-saudi.entrypoints=websecure"
      - "traefik.http.routers.tvs-saudi.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-saudi.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-mexico:
    build: ./tvs
    environment:
      - COUNTRY_CODE=mexico
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-mexico.rule=Host(`mexico.votes.votesys.io`)"
      - "traefik.http.routers.tvs-mexico.entrypoints=websecure"
      - "traefik.http.routers.tvs-mexico.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-mexico.loadbalancer.server.port=8000"
    restart: unless-stopped

  tvs-france:
    build: ./tvs
    environment:
      - COUNTRY_CODE=france
    labels:
      - "traefik.enable=true"
      - "traefik.http.routers.tvs-france.rule=Host(`france.votes.votesys.io`)"
      - "traefik.http.routers.tvs-france.entrypoints=websecure"
      - "traefik.http.routers.tvs-france.tls.certresolver=letsencrypt"
      - "traefik.http.services.tvs-france.loadbalancer.server.port=8000"
    restart: unless-stopped

volumes:
  postgres_data:
```

### Environment File (.env)

```bash
# .env
POSTGRES_PASSWORD=your_secure_password_here
KEYCLOAK_ADMIN_PASSWORD=your_admin_password_here
CLOUDFLARE_API_TOKEN=your_cloudflare_token_here
ACME_EMAIL=admin@votesys.io
```

---

## Traefik Labels Reference

### Basic Service Exposure

```yaml
labels:
  - "traefik.enable=true"                                          # Enable Traefik for this container
  - "traefik.http.routers.myapp.rule=Host(`myapp.votesys.io`)"    # Route by hostname
  - "traefik.http.routers.myapp.entrypoints=websecure"            # Use HTTPS entrypoint
  - "traefik.http.routers.myapp.tls.certresolver=letsencrypt"     # Use Let's Encrypt
  - "traefik.http.services.myapp.loadbalancer.server.port=8000"   # Container port
```

### Path-Based Routing

```yaml
# Route /api/* to backend
- "traefik.http.routers.api.rule=Host(`votesys.io`) && PathPrefix(`/api`)"
```

### Rate Limiting Middleware

```yaml
- "traefik.http.middlewares.ratelimit.ratelimit.average=100"
- "traefik.http.middlewares.ratelimit.ratelimit.burst=50"
- "traefik.http.routers.myapp.middlewares=ratelimit"
```

### Basic Auth Middleware

```yaml
# Generate: echo $(htpasswd -nb admin password) | sed -e s/\\$/\\$\\$/g
- "traefik.http.middlewares.admin-auth.basicauth.users=admin:$$apr1$$..."
- "traefik.http.routers.admin.middlewares=admin-auth"
```

---

## Useful Traefik Middlewares

| Middleware | Purpose |
|------------|---------|
| `redirectscheme` | HTTP → HTTPS redirect |
| `ratelimit` | Request rate limiting |
| `basicauth` | Username/password protection |
| `ipwhitelist` | Restrict by IP |
| `headers` | Add/modify headers (CORS, security) |
| `compress` | Gzip compression |

---

## Deployment Commands

```bash
# Install Docker
curl -fsSL https://get.docker.com | sh

# Clone and deploy
git clone <repo>
cd tvs_vote_app

# Create .env file with secrets
cp .env.example .env
nano .env

# Start all services
docker compose up -d

# View status
docker compose ps

# View logs
docker compose logs -f

# View specific service logs
docker compose logs -f traefik
docker compose logs -f backend

# Restart a service
docker compose restart backend

# Stop everything
docker compose down

# Update and redeploy
git pull
docker compose up -d --build
```

---

## Security Checklist

- [ ] PostgreSQL not exposed (no Traefik labels)
- [ ] Strong passwords in .env
- [ ] .env not committed to git
- [ ] HTTPS enforced (HTTP redirects)
- [ ] Rate limiting on public endpoints
- [ ] Firewall: only 80, 443, 22 open
- [ ] SSH key auth (disable password auth)

---

## DeepSeek API Integration (Optional)

For AI-generated vote questions without local LLM:

**API:** https://platform.deepseek.com
**Pricing:** ~$0.27/1M input tokens, ~$1.10/1M output tokens

```python
from openai import OpenAI

client = OpenAI(
    api_key="sk-...",
    base_url="https://api.deepseek.com/v1"
)

response = client.chat.completions.create(
    model="deepseek-chat",
    messages=[
        {"role": "system", "content": "Create poll questions from news."},
        {"role": "user", "content": news_summary}
    ]
)
vote_question = response.choices[0].message.content
```

---

## Testing SSL (Before Production)

Use Let's Encrypt staging to avoid rate limits:

```yaml
# Add to traefik command (remove for production)
- "--certificatesresolvers.letsencrypt.acme.caserver=https://acme-staging-v02.api.letsencrypt.org/directory"
```

Staging certs won't be trusted by browsers but confirm setup works.
