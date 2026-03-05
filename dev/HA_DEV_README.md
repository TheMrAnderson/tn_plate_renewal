# Home Assistant Development Environment

This directory contains a Docker Compose setup for running a Home Assistant development environment.

## Setup

1. Ensure Docker and Docker Compose are installed.

2. Run the development environment:

   ```bash
   docker compose -f dev/docker-compose.yml up -d
   ```

3. Access Home Assistant at `http://localhost:8123`

4. On first run, you'll need to set up Home Assistant with your location and account.

## Development

- The `custom_components` directory is mounted into the container, so changes to the integration code will be reflected immediately (you may need to restart the integration in HA).

- Configuration files are in `dev/config/`.

- Logs can be viewed with:

  ```bash
  docker compose -f dev/docker-compose.yml logs -f homeassistant
  ```

## Stopping

To stop the environment:

```bash
docker compose -f dev/docker-compose.yml down
```

## Notes

- This uses the latest stable HA version.
- The integration is automatically available in the container.
- For testing config flows, use the UI at http://localhost:8123/config/integrations
