# Home Assistant MCP

This setup uses the third-party `homeassistant-ai/ha-mcp` project.

## Installed Pieces

- `ha_mcp_tools` companion custom component is installed under:

  ```text
  /home/pi/homeassistant/custom_components/ha_mcp_tools
  ```

- The Ansible role `ha_mcp` can run the MCP server container:

  ```text
  ghcr.io/homeassistant-ai/ha-mcp:latest
  ```

This host is configured with a dedicated `MCP Assistant` Home Assistant user,
a long-lived token in the local Ansible env file, and a local Codex MCP entry.

## Recreate Setup

1. In Home Assistant, create a dedicated user named `MCP Assistant`.
2. Log in as that user and create a Long-Lived Access Token.
3. Add these values to `roles/common/files/.env` or 1Password:

   ```yaml
   HA_MCP_ENABLED: true
   HA_MCP_HOMEASSISTANT_URL: "http://127.0.0.1:8123"
   HA_MCP_HOMEASSISTANT_TOKEN: "<long-lived-token>"
   HA_MCP_PORT: "8099"
   HA_MCP_BACKUP_HINT: "normal"
   HA_MCP_ENABLE_FILESYSTEM_TOOLS: "false"
   HA_MCP_ENABLE_YAML_CONFIG_EDITING: "false"
   ```

4. Apply:

   ```bash
   cd /home/pi/rpi-setup
   ansible-playbook playbook.yml
   ```

5. Add the companion integration in Home Assistant:

   ```text
   Settings -> Devices & services -> Add integration -> HA MCP Tools
   ```

6. Add this to `/home/pi/.codex/config.toml`:

   ```toml
   [mcp_servers.ha-mcp]
   url = "http://127.0.0.1:8099/mcp"
   enabled = true
   startup_timeout_sec = 30
   tool_timeout_sec = 60
   ```

## Client URL

Use this URL from an MCP-capable client on the LAN/Tailscale network:

```text
http://192.168.1.16:8099/mcp
```

Do not expose this port directly to the internet. Cloudflare Tunnel is not
changed by this setup.

## Safety Defaults

Filesystem and YAML editing tools are disabled by default. Enable them only when
you explicitly want AI-assisted config or dashboard file editing.
