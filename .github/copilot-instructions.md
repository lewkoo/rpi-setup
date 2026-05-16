# Copilot Instructions for Raspberry Pi Automated Setup

## Project Overview
This repository uses **Ansible** to automate the setup of a Raspberry Pi for self-hosted services. It provisions Docker, VPN, monitoring, dashboards, and secure remote access. The main entrypoint is `playbook.yml` with roles in `roles/`.

## Architecture & Workflow
- **Ansible Playbook**: `playbook.yml` orchestrates all setup steps. Each service is a role under `roles/`.
- **Roles**: Each subfolder in `roles/` (e.g., `grafana`, `pihole`, `tailscale`) contains a `tasks/main.yml` for service-specific automation.
- **Inventory**: Hosts are defined in `inventory.ini`.
- **Configuration**: `ansible.cfg` sets Ansible options.
- **Common Files**: Shared files for roles are in `roles/common/files/`.

## Key Patterns & Conventions
- **Role Structure**: Each role follows the Ansible standard: `tasks/main.yml` is the entrypoint for tasks.
- **Service Boundaries**: Each service is isolated in its own role. Cross-service dependencies are managed via Ansible task ordering.
- **Idempotency**: All tasks should be idempotent (safe to re-run).
- **Secrets & Sensitive Data**: Do not hardcode secrets. Use Ansible Vault or environment variables for sensitive values.
- **Extending**: To add a new service, create a new role in `roles/` and add it to `playbook.yml`.

## Developer Workflows
- **Run Setup**: `ansible-playbook -i inventory.ini playbook.yml`
- **Debugging**: Use `-vvv` for verbose output. Example: `ansible-playbook -i inventory.ini playbook.yml -vvv`
- **Role Testing**: Test individual roles by limiting the playbook run to specific tags or hosts.
- **Adding Services**: Add a new role, update `playbook.yml`, and ensure idempotency.

## External Integrations
- **Cloudflare Tunnel**: Role for secure remote access.
- **Tailscale**: Role for VPN setup.
- **Docker**: Base for most services; managed via its own role.

## Examples
- To add a new monitoring service, create `roles/new_service/tasks/main.yml` and add the role to `playbook.yml`.
- To update VPN configuration, edit `roles/tailscale/tasks/main.yml`.

## References
- Main playbook: `playbook.yml`
- Inventory: `inventory.ini`
- Roles: `roles/*/tasks/main.yml`
- Common files: `roles/common/files/`

---
**Feedback:** If any section is unclear or missing, please specify so it can be improved for future AI agents.
