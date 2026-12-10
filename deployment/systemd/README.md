# Always-on Antigravity worker

Odoo and PostgreSQL use Docker's `restart: unless-stopped` policy. This user
service supervises the Antigravity worker and restarts it if its process exits.
It uses the existing worker-only launcher, so it does not run Compose or restart
Odoo. The local Odoo interface remains available at `http://127.0.0.1:8069` as
long as the machine is powered on and Docker is running.

The service runs as the logged-in Linux user. It needs that user's runtime D-Bus
socket for Antigravity authentication. The account currently has systemd user
lingering enabled, so the user manager can start the service after reboot. An
unlocked Antigravity credential and available provider quota are still required
for live AI requests; service supervision cannot unlock credentials or extend
provider quota.

Install or refresh the unit. Do this when no manually launched worker is active;
then the systemd unit owns the supervised worker process:

```sh
install -D -m 0644 deployment/systemd/antigravity-worker.service \
  "$HOME/.config/systemd/user/antigravity-worker.service"
systemctl --user daemon-reload
systemctl --user enable --now antigravity-worker.service
```

Check service, worker, and Odoo health:

```sh
systemctl --user status antigravity-worker.service --no-pager
deployment/scripts/healthcheck.sh
```

Stop and remove automatic startup:

```sh
systemctl --user disable --now antigravity-worker.service
rm -f "$HOME/.config/systemd/user/antigravity-worker.service"
systemctl --user daemon-reload
```

The unit is project-path-specific. If the checkout moves, update its
`WorkingDirectory`, `ExecStart`, and `PIDFile` paths before installing it.
