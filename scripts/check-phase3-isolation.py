"""Check the rendered stack without exposing connection strings or environment values."""

import json
import re
import subprocess
import sys
from urllib.parse import unquote, urlsplit

project = sys.argv[1]
if not re.fullmatch("campus-phase3-[a-f0-9]{32}", project):
    raise SystemExit("A fresh Phase 3 project identifier is required")
cmd = [
    "docker",
    "compose",
    "-p",
    project,
    "-f",
    "compose.test.yaml",
    "config",
    "--format",
    "json",
]
result = subprocess.run(cmd, capture_output=True)
if result.returncode:
    raise SystemExit("Could not resolve isolated Compose configuration")
stack = json.loads(result.stdout)
services = stack["services"]
if stack["name"] != project or any(
    s.get("ports") or s.get("container_name") or s.get("network_mode")
    for s in services.values()
):
    raise SystemExit("Unexpected exposure or shared resource in acceptance stack")
for resources in ("networks", "volumes"):
    for resource in stack.get(resources, {}).values():
        if resource.get("external") or not resource["name"].startswith(project + "_"):
            raise SystemExit("Resource outside isolated project")
for name, target, database in (
    ("backend", "postgres", "campus_phase3_test"),
    ("backend-tests", "postgres-unit", "campus_phase3_unit_test"),
):
    db = services[target]["environment"]
    app = services[name]["environment"]
    if app["APP_ENV"] != "test" or db["POSTGRES_DB"] != database:
        raise SystemExit("Unexpected test environment")
    for key in ("DATABASE_URL", "TEST_DATABASE_URL"):
        url = urlsplit(app[key])
        if (
            url.scheme != "postgresql+asyncpg"
            or url.hostname != target
            or url.path != "/" + database
            or unquote(url.username or "") != db["POSTGRES_USER"]
            or unquote(url.password or "") != db["POSTGRES_PASSWORD"]
        ):
            raise SystemExit(f"Connection mismatch between {name} and {target}")
print("Isolated database targets, resources and service settings verified")
