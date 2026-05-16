# Secrets Handling

The live deployment still reads `roles/common/files/.env`, but that file is now
generated from 1Password instead of being the source of truth.

## Immediate Rules

- Do not commit `roles/common/files/.env`.
- Keep file mode restrictive on the Pi.
- Commit only `roles/common/files/.env.example` and
  `roles/common/files/.env.1password.tpl`.
- Rotate any token pasted into chats, issue trackers, or public remotes.
- Back up the Restic password separately from the Restic repository.

## 1Password Injection

The playbook installs the 1Password CLI (`op`) on ARM64 and the helper:

```bash
sudo /usr/local/bin/render_secrets_from_1password.sh
```

The helper renders:

```text
roles/common/files/.env.1password.tpl -> roles/common/files/.env
```

Default secret references point at:

```text
op://Solonka/solonka-pi/<FIELD_NAME>
```

Create a 1Password item named `solonka-pi` in the `Solonka` vault with fields
matching the variable names in `.env.1password.tpl`. If you use a different
vault name, pass `OP_VAULT`.

Interactive render:

```bash
op account add
op signin
sudo /usr/local/bin/render_secrets_from_1password.sh
```

For unattended use on the Pi, create a least-privilege 1Password service
account with read access only to that item, then run:

```bash
export OP_SERVICE_ACCOUNT_TOKEN='ops_...'
sudo -E /usr/local/bin/render_secrets_from_1password.sh
ansible-playbook playbook.yml
```

`OP_SERVICE_ACCOUNT_TOKEN` is still secret zero. Keep it outside git. The helper
writes the rendered env file with mode `0600` and fails if any `op://`
reference remains unresolved.

## Alternative Migration

Move to a generated runtime env file plus Ansible Vault source:

1. Create `group_vars/all/vault.yml` with encrypted values:

   ```bash
   mkdir -p group_vars/all
   ansible-vault create group_vars/all/vault.yml
   ```

2. Keep only non-secret defaults in a normal vars file.

3. Add an Ansible template that renders `/home/pi/rpi-setup/runtime/.env` with
   mode `0600`.

4. Update runtime scripts to read the rendered runtime env path.

5. Stop tracking `roles/common/files/.env` and store only `.env.example`.

This should be done as a separate migration because changing the env path touches
Ansible, Restic, Influx backfill, health checks, Telegram alerts, and Grafana.

## Token Rotation

Rotate the Telegram bot token in BotFather because it was pasted into chat.
After rotation, update:

```text
TELEGRAM_BOT_TOKEN
```

Then test:

```bash
sudo /usr/local/bin/send_telegram_alert.py "Solonka Pi Telegram token rotated."
```
