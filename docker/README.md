# Docker

This directory contains the Docker image definitions and local development
environments for the Airflow Code Editor plugin.

## Contents

- `Dockerfile` builds the production image based on an Apache Airflow image.
- `Dockerfile.dev` builds the Airflow 3 development image.
- `docker-compose.yaml` starts a local Airflow 3 environment with PostgreSQL.
- `Makefile` provides image build, release, and development commands.
- `dags/` contains DAG files available to the local environments.
- `airflow2/` contains a separate Airflow 2 development environment.

## Airflow 3 Development

Build the development image:

```bash
cd docker
make dev-image
```

The development image includes the plugin dependencies and test tools. Source
files and tests are mounted from the repository, so changes are available
without rebuilding the image.

The available targets are:

```text
make dev-shell   Start an interactive shell
make standalone  Start an all-in-one Airflow process
make api-server  Start the Airflow API server
make scheduler   Start the Airflow scheduler
make test        Run the test suite
make coverage    Run tests with coverage
```

For example, start the API server and open
<http://localhost:8080>:

```bash
make api-server
```

The development targets clone `airflow-maintenance-dags` into `dags/` if it is
not already present. They also enable the Code Editor and mount the Airflow
home and logs directories.

The predefined development users are `admin`, `op`, `user`, and `viewer`.
The password for each user is the same as its username.

## Airflow 2 Development

The `airflow2/` directory is a separate development environment for Airflow
2.11 compatibility testing.

From that directory:

```bash
cd docker/airflow2
make dev-image
make dev-shell
```

The environment serves Airflow on <http://localhost:8081>.

Available targets include:

```text
make dev-shell   Start an interactive shell
make standalone  Start an all-in-one Airflow process
make webserver   Start the Airflow webserver
make scheduler   Start the Airflow scheduler
make test        Run the test suite
make coverage    Run tests with coverage
```

## Production Image

Build the production image from this directory:

```bash
make image
```

The build uses the Airflow and plugin versions defined at the top of the
`Makefile`. It creates the following local tags:

- `airflow-code-editor:latest`
- `airflow-code-editor:<airflow-version>`
- `airflow-code-editor:<airflow-version>-<plugin-version>`

The image is also published to Docker Hub and GitHub Container Registry. To
publish the configured tags:

```bash
make push
```

Requires Docker authentication for `andreax79/airflow-code-editor` and
`ghcr.io/andreax79/airflow-code-editor`.

## Docker Compose

> The Docker Compose configuration is for local development only. It uses
> development credentials and does not implement production security,
> persistence, or configuration settings.

Start the local Airflow 3 environment:

```bash
cd docker
make image
docker compose up
```

Open <http://localhost:8080>. The local administrator account is:

- Username: `admin`
- Password: `admin`

Example DAGs are enabled and the DAG directory is mounted from `dags/`. Logs
are written to `logs/`, and PostgreSQL data is retained in the
`postgres-db-volume` Docker volume.

Set `AIRFLOW_CODE_EDITOR_IMAGE_NAME` to override the image used by Compose:

```bash
AIRFLOW_CODE_EDITOR_IMAGE_NAME=airflow-code-editor:latest docker compose up
```
