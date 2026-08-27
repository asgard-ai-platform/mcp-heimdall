# Contributing

Thank you for contributing to mcp-heimdall!

## Before You Start

The tool surface is **read-only by design** and stays that way — see [Scope](README.md#scope)
and [Boundaries](README.md#boundaries) in the README. Pull requests that add write
(`POST` / `PUT` / `PATCH` / `DELETE`) tools will be asked for a design discussion first.

## Setup

```bash
git clone https://github.com/asgard-ai-platform/mcp-heimdall.git
cd mcp-heimdall
uv sync
cp .env.example .env
# Edit .env with your credentials
```

## Adding a New Tool

1. **Choose module**: Pick an existing file in `src/mcp_heimdall/tools/` or create a new `src/mcp_heimdall/tools/{domain}_tools.py`
2. **Import helpers**: 
   ```python
   from ..connectors.rest_client import api_get
   from ..app import mcp
   ```
3. **Write the tool**:
   ```python
   from typing import Annotated
   from pydantic import Field
   from ..app import mcp
   from ..connectors.rest_client import api_get

   @mcp.tool()
   def my_new_tool(
       workspace_id: Annotated[str, Field(description="Workspace ID")],
       param: Annotated[str, Field(description="What this param does")] = "default",
   ) -> dict:
       """What this tool does — shown in MCP tools/list."""
       data = api_get("endpoint_key", path_params={"id": param})
       return {"result": data}
   ```
4. **Register**: If you created a new module, add it to the imports in `src/mcp_heimdall/server.py`:
   ```python
   from .tools import your_new_module  # noqa: F401
   ```
5. **Test**: Add a test case in `tests/test_all_tools.py`
6. **Verify**: Run `uv run pytest tests/test_all_tools.py -v`

## Code Conventions

- English for code, docstrings, and tool descriptions
- Use connector helpers from `src/mcp_heimdall/connectors/` — never call `requests` directly in tool functions
- Use relative imports within the package: `from ..app import mcp`, `from ..config.settings import ...`
- All tools return `dict`
- Use Pydantic `Field()` with `Annotated` for parameter descriptions and defaults
- Use `Annotated[type, Field(...)]` pattern to avoid FieldInfo leaks when calling functions directly

## Testing

All tests use mocked HTTP responses:
```bash
# Validate credentials against live API
uv run python scripts/auth/test_connection.py

# Run all tool unit tests (no live API needed)
uv run pytest tests/test_all_tools.py -v
```

## Checking For Endpoint Drift

`src/mcp_heimdall/config/settings.py` maps each tool to a hand-written API path, so a
path that moves or retires upstream only surfaces as a runtime 404 in a user's MCP
client. If you have an OpenAPI or Swagger document for the Heimdall API, check the map
against it:

```bash
python3 scripts/check_endpoint_drift.py --openapi /path/to/spec.json
```

Every endpoint must exist in the spec and declare `get`; the reverse is not checked,
because the tool surface is an intentional subset. The spec is not public, so the check
is opt-in and not part of CI — run it whenever you touch the endpoint map or cut a release.

## Pull Requests

1. Fork the repository
2. Create a feature branch: `git checkout -b feat/add-workspace-export`
3. Make your changes
4. Run tests to ensure they pass
5. Submit a PR with a clear description of the changes and any new tools added
