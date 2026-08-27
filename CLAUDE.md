# mcp-heimdall

**Heimdall** — Asgard 內容管理平台的 MCP (Model Context Protocol) 伺服器，提供 AI 可呼叫的只讀工具。

## 定位與邊界

這個 repo 是**公開**的：程式碼在 GitHub，套件發佈於 PyPI (`mcp-heimdall`)，並列於 Asgard 開源目錄與官網。任何改動都是對外發佈。

它的服務對象是**外部 MCP client**（Claude Code、Claude Desktop、VS Code 等），憑證由使用者自備，工具面**只讀**。

Asgard 自家產品內部的 agent **不走這條路** —— 那邊直接以產品配發的受限憑證呼叫 Heimdall REST API，工具面含新建操作。兩邊在讀取面重疊是設計使然，**不要**把任一邊當成另一邊的重複實作而「收斂」掉。

因此在這個 repo 工作時：

- **不要**新增寫入（POST / PUT / PATCH / DELETE）工具。唯讀是這個套件對外的安全承諾，寫在 README 的 Boundaries。
- **不要**把產品內 agent 的業務流程搬進來。這裡只提供資源讀取的原始能力。
- **不要**連結或引用私有後端 repo、內部票號、非公開 API 文件。README 的 Boundaries 明文如此。
- 端點對應表（`config/settings.py`）為手寫，會與後端漂移。改動端點後執行：
  `python3 scripts/check_endpoint_drift.py --openapi <path-to-api-spec.json>`
  （規格檔非公開，需自備；因此不在公開 CI 內。）

## 設置

```bash
# 安裝依賴
uv sync

# 設定認證
cp .env.example .env
# 編輯 .env — 設定 HEIMDALL_API_TOKEN；HEIMDALL_API_BASE_URL 可選
```

## 執行

```bash
uv run mcp-heimdall
```

## 測試

```bash
# 測試連線
uv run python scripts/auth/test_connection.py

# 執行所有工具測試
uv run pytest tests/test_all_tools.py -v
```

## 架構

```
stdio (JSON-RPC 2.0)
  → mcp-heimdall (console script entry point)
    → src/mcp_heimdall/server.py (entry point, side-effect imports trigger tool registration)
      → src/mcp_heimdall/app.py (MCPServer singleton)
        → src/mcp_heimdall/tools/*.py (@mcp.tool() decorated functions)
          → src/mcp_heimdall/connectors/rest_client.py (HTTP REST connector)
            → src/mcp_heimdall/auth/bearer.py (Bearer token authentication)
              → src/mcp_heimdall/config/settings.py (API endpoints, URL builder)
```

## 工具概覽

26 個 MCP 工具涵蓋 12 個資源類型：

- **Workspace**: list, get
- **Article**: list, get, list_templates, get_template
- **Avatar**: list, get
- **Account**: list, get, get_by_avatar
- **App**: list, get
- **Blob**: list
- **Content Source**: list, get
- **Mission**: list, get, export, list_contents, get_content
- **Publication**: list, get
- **Topic**: list, get, list_categories

## 關鍵模式

- **套件結構**: `src/mcp_heimdall/` — 標準 src-layout 結構
- **單例模式**: `app.py` 建立 `MCPServer` 實例
- **裝飾器註冊**: `@mcp.tool()` 配合 Pydantic `Annotated[type, Field(...)]`
- **工具發現**: `server.py` 匯入工具模組以觸發註冊
- **連接器**: 僅使用 REST API connector（`rest_client.py`）
- **認證**: Bearer Token 認證（`auth/bearer.py`）
- **相對匯入**: 所有工具使用相對匯入 (`from ..app import mcp`, `from ..connectors.rest_client import api_get`)

## 新增工具

1. 選擇適當的工具模組在 `src/mcp_heimdall/tools/` 中
2. 匯入連接器: `from ..connectors.rest_client import api_get`
3. 使用 `@mcp.tool()` 裝飾器編寫工具函數
4. 若建立新模組，在 `src/mcp_heimdall/server.py` 中新增匯入
5. 在 `tests/test_all_tools.py` 中新增測試

## 程式碼規範

- 英文編寫所有程式碼、文件字串和工具說明
- 使用 `Annotated[type, Field(...)]` 模式作為參數描述和預設值
- 所有工具返回 `dict`
- 在工具函數中絕不直接呼叫 `requests` — 使用連接器幫手
- 使用相對匯入以保持套件獨立性
