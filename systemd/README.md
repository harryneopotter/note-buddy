# CTAE Systemd Service Setup

## Services

- `ctae-api.service` — FastAPI web server (port 8000)
- `ctae-worker@.service` — RQ worker instances (run 2)
- `ctae-cleanup.service` + `ctae-cleanup.timer` — temp file cleanup (hourly)

## Installation

```bash
# Copy service files
sudo cp ctae-api.service ctae-worker@.service ctae-cleanup.service ctae-cleanup.timer /etc/systemd/system/
sudo systemctl daemon-reload

# Enable services
sudo systemctl enable --now redis-server
sudo systemctl enable --now ollama
sudo systemctl enable --now ctae-api
sudo systemctl enable --now ctae-worker@{1,2}
sudo systemctl enable --now ctae-cleanup.timer

# Check status
sudo systemctl status ctae-api ctae-worker@1 ctae-worker@2
```

## Tailscale Quick Setup

Use `ctae-api-tailscale.service` for Tailscale-only access:

```bash
# Run setup script
sudo /home/ryzen/llama/audio-app/scripts/setup-tailscale.sh

# Start CTAE on Tailscale IP
/home/ryzen/llama/audio-app/scripts/start-tailscale.sh

# Or install the systemd service
sudo cp ctae-api-tailscale.service /etc/systemd/system/
sudo systemctl enable --now ctae-api-tailscale
```

The `start-tailscale.sh` script automatically:
- Gets your Tailscale IPv4 address
- Updates `.env` with the correct CORS origin
- Starts uvicorn bound to the Tailscale IP

## Tailscale Setup (access over Tailnet only)

The API binds to `0.0.0.0:8000`. To restrict to Tailscale:

```bash
# Install Tailscale
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up

# Get your Tailscale IP
tailscale ip -4

# Edit ctae-api.service: change --host 0.0.0.0 to --host <your-tailscale-ip>
sudo nano /etc/systemd/system/ctae-api.service
sudo systemctl restart ctae-api

# Or use Tailscale funnel (expose without firewall changes):
sudo tailscale funnel 8000
```

## Starting / Stopping

```bash
sudo systemctl start ctae-api
sudo systemctl stop ctae-api
sudo systemctl restart ctae-worker@1
sudo systemctl restart ctae-worker@2
```

## Logs

```bash
journalctl -u ctae-api -f
journalctl -u ctae-worker@1 -f
journalctl -u ctae-cleanup.service -f
```