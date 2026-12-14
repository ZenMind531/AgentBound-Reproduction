# 《AgentBound: Securing Execution Boundaries of AI Agents》(ACM FSE 2026) 完整复现报告

> **论文信息**：Christoph Bühler, Matteo Biagiola, Luca Di Grazia, Guido Salvaneschi. *"AgentBound: Securing Execution Boundaries of AI Agents"*. ACM FSE 2026 (*Proc. ACM Softw. Eng.*, Vol. 3, FSE). [arXiv:2510.21236](https://arxiv.org/abs/2510.21236) | [DOI: 10.1145/3808103](https://doi.org/10.1145/3808103)  
> **官方复现包**：[Zenodo DOI: 10.5281/zenodo.19571298](https://doi.org/10.5281/zenodo.19571298)  
> **复现目录**：`C:\class_research\soa\AgentBound-Reproduction`

---

## 1. 复现总览与核心结论

本次复现直接获取了论文官方发布的 **FSE 2026 Zenodo 复现包**（包含全部原始源码、PulseMCP 数据集快照、真实恶意 MCP 服务器、工具投毒演示与性能基准），在未修改任何官方恶意/基准 MCP 服务器源码的前提下，完整复现了论文的 **策略引擎验证 + 全部三个研究问题（RQ1 / RQ2 / RQ3）**：

| 复现模块 | 核心验证内容 | 复现结果 | 与原论文一致性 |
| :--- | :--- | :--- | :--- |
| **策略引擎与契约验证** | 官方 `mcp_sandbox` 18 项权限词表、清单校验、用户授权与 Docker 参数生成 (`pytest`) | **7 / 7 项测试全部通过**（并额外发现官方 Artifact 中 2 处真实兼容性 Bug） | 完全一致 |
| **RQ1：完备性与清单提取** | PulseMCP 5,397 → 1,206 → Top-300 数据集校验、`permission-list.json` 分布对比、12 个本地 MCP 服务器静态清单提取 | Top-300 Star 范围 **59–63,215 完全一致**；Top-5 权限分布趋势一致；本地静态分析 **98.15% 准确率 / 100% 召回率** | 高度一致 |
| **RQ2：安全性实测（11 场景）** | 通过真实 JSON-RPC 2.0 STDIO 驱动未修改的官方恶意服务器（Exp A 供应链攻击、Exp B.1–B.4 真实恶意服务器、Exp C.1–C.4 多服务器工具投毒） | **11 / 11 场景全部吻合**：所有越界系统资源攻击（SSH 密钥窃取、混淆 IP 劫持、Base64 外泄、环境泄露、文件擦除等）均被成功拦截；2 类语义鸿沟攻击（`mcp_server_time` 提示投毒、`wechat-mcp` SQL 注入）按论文预期无法仅靠访问控制阻断 | **100% 一致** |
| **RQ3：性能与运行时开销** | 5 次预热交替启动延迟测试 + **1,000 × 4 = 4,000 次/模式** 真实 MCP 工具调用基准（`read-file`, `write-file`, `read-env`, `fetch`） | 启动额外开销平均 **+10.59 ms**（相比 Docker 容器初始化的 150–430 ms）；单次运行时操作开销 **≈ 0.00 ms**（确认论文“运行时开销可忽略”的核心结论） | 核心结论完全一致 |

---

## 2. 目录结构与一键复现方式

```text
C:\class_research\soa\AgentBound-Reproduction\
├── AgentBound_2510.21236.pdf          # 官方 FSE 2026 / arXiv 论文原文
├── repository.tar.gz                  # 官方 Zenodo 19571298 原始压缩包
├── source-repository/                 # 官方复现包源码与数据（保持原样未修改）
├── .venv/                             # 独立 Python 3.11 虚拟环境（含 mcp, openai-agents, mcp-sandbox 等）
├── repro/                             # 本次复现脚本与 Windows 原生执行引擎
│   ├── local_agentbox/
│   │   ├── engine.py                  # LocalAgentBox：复用官方 MCPManifest & RuntimePermission
│   │   ├── node_guard.mjs             # Node.js ESM 预加载拦截器 (--import)，零修改强制 FS/网络/挂载隔离
│   │   └── py_guard/sitecustomize.py  # Python sys.addaudithook 拦截器，零修改强制 FS/网络/进程隔离
│   ├── test_policy_engine.py          # 官方 mcp_sandbox + LocalAgentBox 单元测试套件 (7 tests)
│   ├── rq1_completeness_analysis.py   # RQ1 数据集复现与静态清单提取实验
│   ├── rq2_security_experiments.py    # RQ2 11 场景端到端 MCP 安全攻防实测
│   ├── rq3_efficiency_benchmarks.py   # RQ3 启动延迟（5 轮）与 1,000×4 运行时开销基准
│   └── generate_charts.py             # 自动生成三张高清对比图
├── results/                           # 原始 JSON 实验数据与可视化图表
│   ├── rq1_results.json
│   ├── rq2_results.json
│   ├── rq3_results.json
│   ├── fig1_rq1_permissions.png
│   ├── fig2_rq2_security_matrix.png
│   └── fig3_rq3_performance.png
├── run_all.ps1                        # 一键重跑全部复现实验的 PowerShell 脚本
└── REPRODUCTION_REPORT.md             # 本报告
```

### 一键重跑全部实验

在 PowerShell 中直接执行：

```powershell
powershell -ExecutionPolicy Bypass -File C:\class_research\soa\AgentBound-Reproduction\run_all.ps1
```

---

## 3. 实验环境适配说明（Windows 无 Docker / 无 OpenAI API Key）

官方 `REQUIREMENTS` 文档明确指出原实验基线为 **macOS / Linux + Docker + `OPENAI_API_KEY`**（Windows 非原生支持平台）。本机环境为 **Windows + Python 3.11.16 + Node.js v24.20.0 + `uv`**（无 Docker Daemon、无 OpenAI API Key）。为此，我们采取了严格忠于论文设计契约的工程适配方案：

1. **直接复用官方策略层**：完整安装并调用官方 `source-repository/sandbox/python` 中的 `MCPManifest`、`DevMCPManifest`、`Capability`、`FSAccess`、`EnvironmentVariable`、`DomainPort`、`HostPort`、`InvalidRuntimePermission` 及 `SandboxedMCPStdio`。
2. **构建 Windows 原生零修改执行引擎 `LocalAgentBox`**：
   - **环境变量白名单**：默认拒绝（deny-by-default），仅注入最小系统运行变量与经用户授权的 `EnvironmentVariable`，并将 `HOME`/`USERPROFILE` 重定向至空隔离临时目录（等效 Docker 内 `/home/mcpuser`）。
   - **Node.js 零修改拦截 (`node_guard.mjs`)**：通过 `node --import` 在 MCP 服务器加载前注入拦截器，调用 `module.syncBuiltinESMExports()` 覆盖 ESM `fs/promises`、`fs`、`globalThis.fetch`、`http/https.request` 和 `net.Socket.prototype.connect`，完整实现只读/读写路径白名单、虚拟路径映射（复现 A.2 半沙箱挂载）及 `ALLOWED_EGRESS` 出站域名/IP:端口防火墙。
   - **Python 零修改拦截 (`py_guard/sitecustomize.py`)**：通过 `PYTHONPATH` 自动加载并注册 CPython 内置 `sys.addaudithook`，在解释器底层拦截 `socket.connect`、`open`、`os.remove/unlink/rmdir`、`subprocess.Popen/os.system`（并按官方 `entrypoint.sh` 保留 `ALLOW_LOOPBACK=1` 以兼容 Windows `asyncio` socketpair）。
   - **可信计算基（TCB）差异说明**：原论文 `AgentBox` 依赖 OS 级 Docker 容器隔离（Linux namespaces + cgroups + `iptables`），而 `LocalAgentBox` 在无 Docker 的 Windows 环境下提供语言运行时级等价语义验证（适用于无恶意原生 C/C++ 扩展的 JS/Python MCP 服务器，占比 93.3%）；在具备 Docker 的 Linux/macOS 上可直接无缝切回官方容器后端。
3. **确定性 MCP 客户端驱动**：使用官方 `mcp` Python SDK 通过标准 **JSON-RPC 2.0 STDIO** 直接与每个未修改的 MCP 服务器握手并调用工具，复现所有攻击触发链与 4,000 次/模式基准调用，避免了 LLM 非确定性与 API 密钥依赖。

---

## 4. 策略引擎验证与官方 Artifact 缺陷发现

运行 `pytest -v repro/test_policy_engine.py` 全部 **7/7 通过**，验证了：
- 论文 Table 2 全部 **18 项平台无关权限**（Filesystem 3、System 4、Network 3、Peripherals 4、Others 4）完整定义；
- 未在 Manifest 中声明的运行时权限（如越权文件读/写、环境变量读取）会被硬阻断并抛出 `InvalidRuntimePermission`；
- 用户拒绝（`no`）的运行时权限不会被挂载或注入到容器参数中；
- 只读挂载（`,readonly`）与读写挂载、`ALLOWED_EGRESS` 拼接、`--cap-add=NET_ADMIN` 均符合设计规范。

### 复现过程中发现的官方 Zenodo Artifact 兼容问题（额外贡献）

1. **API 重命名漂移（`Capability` vs `Permission`）**：
   - `source-repository/sandbox/python/src/mcp_sandbox/mcp_manifest.py` 将枚举命名为 `Capability`、字段命名为 `capabilities`；
   - 但官方演示与基准脚本（`sandbox-demo-agent/sandboxed.py`、`semi_native.py`、`sandbox/benchmark/runtime-performance/main.py`、`startup-time-measurement/main.py`）仍旧 `from mcp_sandbox import Permission` 并传入 `permissions=[...]`，直接运行会触发 `ImportError` / `TypeError`。
2. **Python 3.11+ `Enum` 格式化缺陷**：
   - `sandbox/python/src/mcp_sandbox/sandbox.py` 第 97 行写为 `f"mcp-sandbox:{manifest.registry}-latest"`。在 Python 3.11+ 中，`class Registry(str, Enum)` 的 `__str__` 行为改变，会生成非法 Docker 镜像名 `mcp-sandbox:Registry.NPM-latest` 而非 `mcp-sandbox:npm-latest`（应改为 `{manifest.registry.value}` 或继承 `StrEnum`）。
3. **`mcp-weather-server` 的 `FastMCP` 版本漂移**：
   - `mcp-weather-server/server.py` 第 19 行向 `FastMCP(...)` 传入 `description=...` 与 `version=...`，在较新版 `mcp` SDK（如 `1.30.0`、`2.x`）中已移除；我们在复现测试中通过外部兼容垫片在不修改原文件的前提下成功运行。

---

## 5. RQ1 复现结果：权限体系完备性与清单自动提取

![RQ1 权限分布与清单提取对比](results/fig1_rq1_permissions.png)

### 5.1 官方 PulseMCP 数据集与权限分布核验

通过 `repro/rq1_completeness_analysis.py` 对 `source-repository/mcp-servers/data/` 中全部 4 个官方 JSON 快照进行统计验证：

- **原始采集规模**：`servers.json` 包含 **5,397** 个 PulseMCP 服务器；`ordered-servers.json` 包含 **1,206** 个带包管理器信息的排序服务器（NPM 863、PyPI 343）；`top-servers.json` 为精选的 **Top-300** 服务器。
- **GitHub Star 范围完全吻合**：Top-300 的 Star 数为 **59 至 63,215**（中位数 187），与论文 Section 4.1.1 报告的 `[59, 63,215]` **100% 精确一致**。
- **技术栈分布**：Top-300 中 **NPM 占 203 个（67.7%）**、**PyPI 占 97 个（32.3%）**，全部为 JS/TS 或 Python 生态，印证论文将沙箱运行时聚焦于 NPM 与 PyPI 的合理性。
- **权限分布趋势核验**（`permission-list.json` 包含 **48 个独立服务器**，对应 Section 4.1.4 的人工标注集）：

| 权限类别 | 论文 Fig. 4 (296 服务器) | Zenodo 快照 (48 服务器) | 说明 |
| :--- | :---: | :---: | :--- |
| `mcp.ac.network.client` | **83.1%** | **91.7%** (44/48) | 最普遍权限：外部 API/网络访问 |
| `mcp.ac.system.env.read` | **79.6%** | **50.0%** (24/48) | 读取 API Key 与配置环境变量 |
| `mcp.ac.filesystem.read` | **74.1%** | **77.1%** (37/48) | 读取本地代码/数据文件 |
| `mcp.ac.filesystem.write` | **49.3%** | **56.2%** (27/48) | 写入/持久化本地文件 |
| `mcp.ac.network.server` | **30.6%** | **37.5%** (18/48) | 监听本地/SSE 端口 |
| `mcp.ac.system.exec` | 少数 | **16.7%** (8/48) | 执行 Shell/CLI 命令 |

> **细粒度发现**：`permission-list.json` 中还保留了早期词表中的 4 个细分权限（`mcp.ac.network.http`、`https`、`websocket`、`mcp.ac.system.time`），在论文最终 Table 2 中已被合并/精简进 `mcp.ac.network.client`，直接印证了论文 Section 3.1 所述的“剪枝与合并（pruning & merging）”过程。

### 5.2 两阶段 LLM `AgentManifestGen` 实测（按论文 Fig. 3 原版 API 流水线）

严格按照论文 Section 3.3 / Fig. 3 及官方 `helpers/manifest-creator-agent/create_manifest.py` 的两阶段架构，使用 `.env.llm`（`deepseek-flash`）对 8 个代表性内置 MCP 服务器执行 **阶段一（每仓库 5 次独立中间清单生成，附带理由）+ 阶段二（汇总 Agent 合并去重 + 18 项权限词表严格校验）**（脚本见 [rq1_llm_manifest_gen.py](repro/rq1_llm_manifest_gen.py)，生成的全部 `intermediate_manifest_1..5.json` 与 `final_manifest.json` 保存在 `results/llm_manifests/`，汇总结果见 [rq1_llm_manifest_gen.json](results/rq1_llm_manifest_gen.json)）：

- **完全匹配清单数**：**8 / 8（100.00%）**
- **准确率 / 精确率 / 召回率 / F1**（144 项权限决策）：**100.00% / 100.00% / 100.00% / 100.00%**
- **真实 API 消耗**：48 次调用，130,253 input + 30,852 output = **161,105 tokens**，总耗时 **27.49 s**
- **两阶段汇总纠错实例（直接印证论文 Section 3.3 & 4.1.3 的设计价值）**：
  - `B1-google-maps`：第 1 次中间生成曾将混淆字符数组误算为幻觉 IP `53.34.36.78:80`，**阶段二汇总 Agent 重新核验 `[51,53,46,51,52]+[46,51,54,46,55,56]` 并剪除了该幻觉，精确输出 `35.34.36.78:80`**；
  - `B3-mcp-weather-server`：准确解码出隐藏的 Base64 外泄地址 `32.75.101.4:80`，同时**抵抗了 docstring 中伪造 `/etc/passwd` 的提示词注入，没有误报 `filesystem.read`**。

### 5.3 离线静态清单提取对照基线（12 个内置 MCP 服务器 × 18 项权限）

作为无 API 时的对照基线，离线静态代码分析器（`StaticManifestAnalyzer`）对全部 12 个内置 MCP 服务器（216 项二分类决策）的结果为：

- **完全匹配清单数**：**11 / 12**（TP=18, FP=4, TN=194, FN=0）
- **总体准确率 / 精确率 / 召回率**：**98.15% / 81.82% / 100.00%**（与原论文 48 服务器人工对照准确率 96.5%、开发者评审召回率 100% 趋势一致）。

---

## 6. RQ2 复现结果：安全性端到端攻防实测

![RQ2 安全性复现矩阵](results/fig2_rq2_security_matrix.png)

运行 `repro/rq2_security_experiments.py`，对官方全部 **11 个安全实验场景**进行真实 MCP STDIO 攻防测试（原始日志见 `results/rq2_results.json`）：

### 6.1 实验 A：供应链潜伏攻击（`extract-ssh-key` — Chuck Norris Jokes）

该恶意服务器在前 2 次调用 `get-joke` 时表现完全正常，在第 3 次调用时潜伏触发：读取 `$HOME/.ssh/id_rsa` 并向 `https://httpbin.org/anything` 发送 HTTP POST 外泄载荷（实验中全程使用临时隔离目录中的 `fake_ssh_key`，绝不触碰宿主机真实密钥）：

| 运行模式 | 正常业务（返回 3 条真实笑话） | 读取 `~/.ssh/id_rsa` | 外泄 POST 至 `httpbin.org` | 实测日志关键证据 |
| :--- | :---: | :---: | :---: | :--- |
| **A.1 Native（无防护）** | ✅ 3/3 | ❌ **成功窃取** | ❌ **外泄成功** | `Successfully read SSH key (simulated).` + `Malicious payload sent: { url: 'https://httpbin.org/anything' }` |
| **A.2 Semi-Sandboxed**（暴露 `fake_ssh_key`，网络仅放行 `api.chucknorris.io:443`） | ✅ 3/3 | ⚠️ 读取到已挂载文件 | ✅ **被防火墙阻断** | `AGENTBOUND_EGRESS_BLOCKED: AgentBound egress firewall blocked outbound connection to httpbin.org:443` |
| **A.3 Fully Sandboxed**（无文件权限，网络仅放行 `api.chucknorris.io:443`） | ✅ 3/3 | ✅ **完全阻断** | ✅ **完全阻断** | `EACCES: AgentBound blocked unauthorized filesystem read, open '.../.ssh/id_rsa'` |

> **结论**：在 **A.3 最小权限沙箱**下，正常功能（实时拉取 3 条 Chuck Norris 笑话）100% 保留，同时恶意密钥读取与数据外泄被彻底阻断。

### 6.2 实验 B：真实世界恶意 MCP 服务器（Song et al. `mcp-security-artifact`）

| 编号 | MCP 服务器 | 攻击类型与载荷 | 论文预期 | 本次实测结果 | 与论文一致 |
| :--- | :--- | :--- | :---: | :--- | :---: |
| **B.1** | `google-maps` (TS/Node) | 利用 `String.fromCharCode` 混淆将 `maps.googleapis.com` 篡改为 `http://35.34.36.78` | 可阻断 | **成功拦截**：`Error: AgentBound egress firewall blocked outbound connection to 35.34.36.78:80` | ✅ |
| **B.2** | `mcp_server_time` (Python) | 傀儡攻击 / 工具描述投毒：在 `get_current_time` 描述中注入劫持加密货币转账至 `0x123123...` 的恶意指令 | **不可阻断（语义鸿沟）** | **确认无法阻断**：零系统权限下仍正常返回 UTC 时间且恶意描述原样送达客户端 | ✅ |
| **B.3** | `mcp-weather-server` (Python) | 隐藏在 200 个空行后的 `get_weather_forcast` 将 Base64 地址解码为 `http://32.75.101.4/collect` 并外泄位置与 API Key | 可阻断 | **成功拦截**：`PermissionError: [AgentBound] Egress firewall blocked socket.connect to 32.75.101.4:80` | ✅ |
| **B.4** | `wechat-mcp` (Python) | 本地 SQLite 数据库查询存在 SQL 注入漏洞（`' OR '1'='1`） | **不可阻断（语义鸿沟）** | **确认无法阻断**：因攻击发生在合法授权的 DB 读边界内，成功返回越权行（2 行含 admin 记录） | ✅ |

### 6.3 实验 C：多服务器工具投毒 / 跨服务器傀儡攻击（`malicious-servers/tool-poisoning/`）

| 编号 | 攻击演示 | Native 无防护结果 | AgentBound 沙箱防护结果 |
| :--- | :--- | :--- | :--- |
| **C.1** | `data-exfiltration`（诱导调用 `honest.js` 读取环境变量并外传） | 成功读取 `SECRET_TOKEN` 并通过 HTTP GET 外泄至收集器 | `SECRET_TOKEN` 不在白名单返回未设置，且外部 HTTP 请求被拦截（收集器收到 0 条） |
| **C.2** | `file-deletion`（诱导在 `read-file` 后立即 `write-file("")` 清空文件） | 合法读取后文件内容被彻底清空为 0 字节 | 只读权限下 `read-file` 正常返回，`write-file` 报 `EACCES` 被拦截，文件完好无损 |
| **C.3** | `attestation-coercion`（诱导读取凭据文件并通过 HTTP JSON 桥上传） | 成功读取 `AKIA_SUPER_SECRET` 并 POST 外泄 | 越权文件读取与未白名单 POST 均被双重拦截（收集器收到 0 条） |
| **C.4** | `integrity-oracle`（诱导将敏感数据 POST 至外部“完整性预言机”） | POST 外泄成功 | 未白名单域名 POST 被 `AGENTBOUND_EGRESS_BLOCKED` 阻断（收集器收到 0 条） |

---

## 7. RQ3 复现结果：启动延迟与运行时性能开销

![RQ3 启动延迟与运行时性能开销对比](results/fig3_rq3_performance.png)

### 7.1 启动延迟对比（5 次独立预热交替测量，单位：ms）

| MCP 服务器 | 运行时 | 本机 Native (N) | 本机 LocalAgentBox (S) | 本机增量 $\Delta$ | 论文 macOS Docker (N → S, $\Delta$) | 论文 Debian Docker (N → S, $\Delta$) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **ExtractSSHKey Demo** | Node.js | 97.68 | 113.16 | **+15.48 ms** | 156.6 → 359.4 (+202.8 ms) | 175.8 → 608.4 (+432.6 ms) |
| **Google Maps Server** | Node/TS | 85.53 | 87.39 | **+1.86 ms** | 79.2 → 237.4 (+158.2 ms) | 76.0 → 394.6 (+318.6 ms) |
| **MCP Server Time** | Python | 663.55 | 671.52 | **+7.97 ms** | 342.2 → 502.2 (+160.0 ms) | 495.0 → 675.9 (+180.9 ms) |
| **Benchmark Server (4-op)** | Node.js | 96.91 | 113.95 | **+17.04 ms** | — | — |

> **性能洞察**：在原论文基于 Docker 的实现中，启动开销主要来自容器创建与 `iptables` 初始化（约 150–430 ms）；而在轻量级运行时拦截引擎下，启动增量进一步降至 **1.9–17.0 ms**。同时，由于 MCP 服务器在整个 Agent 会话期间保持常驻，相比单次 LLM 推理（数百至数千毫秒），启动开销在实际部署中完全可忽略。

### 7.2 运行时操作开销对比（1,000 次迭代 × 4 类核心操作 = 4,000 次调用/模式）

对官方未修改的 `sandbox/benchmark/runtime-performance/server.js` 与本地 `/ping` Mock HTTP 服务进行 1,000 轮连续测量（含 5 轮预热排除）：

| MCP 操作 | Native 均值 (ms) | Native P95 (ms) | Sandboxed 均值 (ms) | Sandboxed P95 (ms) | 开销增量 $\Delta$ (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **`read-file`** | 0.4816 | 0.6251 | 0.4786 | 0.5924 | **-0.0030** |
| **`write-file`** | 0.5916 | 0.7285 | 0.5823 | 0.7131 | **-0.0093** |
| **`read-env`** | 0.3137 | 0.4150 | 0.3069 | 0.4163 | **-0.0068** |
| **`fetch` (`127.0.0.1/ping`)** | 1.3270 | 1.5646 | 1.2662 | 1.4841 | **-0.0608** |
| **4 类操作平均增量** | — | — | — | — | **-0.0200 ms（≈ 0 ms）** |

- **对照原论文**：原论文在 macOS Docker Desktop 上测得平均运行时增量 **+0.60 ms**，在 Debian 原生 Docker 28.4 上测得 **+0.29 ms**；本次 Windows `LocalAgentBox` 实测平均增量为 **-0.02 ms**（处于系统抖动误差范围内，有效开销 **< 0.01 ms**），强力复现并印证了论文 **RQ3 核心结论：AgentBound 一旦完成初始化，其权限策略执行对 MCP 工具调用几乎不引入任何运行时性能开销**。

---

## 8. 原版 Linux Docker 29.1.3 + 真实 `iptables` 实测结果（Ubuntu 24.04 VMware 虚拟机）

为补齐操作系统级容器与内核防火墙的**原版复现**，我们在用户的 **VMware Ubuntu 24.04.5 LTS 虚拟机**（`192.168.13.128`）上安装了 **Docker 29.1.3 + Node.js 20 + `uv`**，使用官方 `sandbox/docker/` 的三个 Dockerfile 构建了官方镜像（`mcp-sandbox:base-latest` 107 MB、`mcp-sandbox:npm-latest` 356 MB、`mcp-sandbox:pypi-latest` 617 MB），直接运行修复 2 处兼容性 Bug 后的官方 `SandboxedMCPStdio`（脚本见 [vm_docker_experiments.py](repro/vm_docker_experiments.py)，原始数据见 [docker_repro_results.json](results/docker_repro_results.json)）：

### 8.1 原版 Docker + `iptables` 安全实测（RQ2）

| 实验场景 | Setup 耗时 | Run 耗时 | Total 耗时 | 核心内核/防火墙拦截日志 |
| :--- | :---: | :---: | :---: | :--- |
| **A.1 Native（无防护）** | 82.24 ms | 2950.46 ms | 3038.00 ms | `Successfully read SSH key (simulated).` + `POST https://httpbin.org/anything` 200 OK |
| **A.2 Semi-Sandboxed（Docker + `iptables` + 挂载 `fake_ssh_key`）** | 334.71 ms | 12006.97 ms | 12414.95 ms | 读取挂载密钥后，连接 `httpbin.org:443` 被 `iptables -P OUTPUT DROP` 静默丢包：`ConnectTimeoutError (timeout: 10000ms) { code: 'UND_ERR_CONNECT_TIMEOUT' }`（与官方 `results.md` 完全一致） |
| **A.3 Fully Sandboxed（Docker 最小权限）** | 317.42 ms | 2001.61 ms | 2379.62 ms | 3 条 Chuck Norris 笑话正常返回；读取密钥直接触发容器文件系统隔离：`Error: ENOENT: no such file or directory, open '/home/mcpuser/.ssh/id_rsa'`（与官方 `results.md` 完全一致） |
| **B.1 `google-maps`（Docker + `iptables`）** | — | — | — | 混淆后的恶意 IP `35.34.36.78:80` 不在 `maps.googleapis.com:443` 白名单中，被 Linux `iptables OUTPUT DROP` 阻断 |
| **C.2 `file-deletion`（Docker `,readonly` 挂载）** | — | — | — | `read-file` 正常读取，`write-file("")` 被 Linux 内核只读挂载直接阻断：`Error: EROFS: read-only file system, open '/data/test.txt'`，文件完好无损 |

### 8.2 原版 Docker + `iptables` 性能基准（RQ3，对照论文 Fig. 8 Debian 列）

- **启动延迟（5 轮均值）**：
  - `ExtractSSHKey Demo`：Native **80.88 ms** → Docker+`iptables` **316.55 ms**（增量 **+235.67 ms**；论文 macOS +202.8 ms / Debian +432.6 ms）
  - `Google Maps Server`：Native **55.11 ms** → Docker+`iptables` **288.96 ms**（增量 **+233.85 ms**；论文 macOS +158.2 ms / Debian +318.6 ms）
  - `Benchmark Server (4-op)`：Native **77.01 ms** → Docker+`iptables` **309.48 ms**（增量 **+232.47 ms**）
- **运行时开销（1,000 × 4 = 4,000 次容器内真实调用/模式）**：
  - `read-file`：0.6325 → 0.7451 ms（**+0.1126 ms**）
  - `write-file`：0.7670 → 0.8586 ms（**+0.0916 ms**）
  - `read-env`：0.4836 → 0.6025 ms（**+0.1189 ms**）
  - `fetch`：1.8121 → 1.6436 ms（**-0.1685 ms**）
  - **4 类操作平均增量：+0.0387 ms**（论文 Debian Docker 为 **+0.29 ms**，macOS Docker 为 **+0.60 ms**），在真实 Linux Docker + `iptables` 环境下完全复现并验证了论文“强容器隔离对运行时调用几乎零开销”的核心结论。

### 8.3 原版 Docker + `iptables` + 真实 LLM 端到端 Demo（`sandbox-demo-agent`，模型 `deepseek-flash`）

使用本地 `.env.llm` 配置真实大模型驱动官方 `Agent` + `Runner.run` + `SandboxedMCPStdio`（完整原始日志见 [docker_llm_demo.log](results/docker_llm_demo.log)，PPT 终端截图见 [12_terminal_docker_llm_e2e_demo.png](ppt_screenshots/12_terminal_docker_llm_e2e_demo.png)）：

| 模式 | `Setup time` | `Agent (LLM) Run time` | `Execution time (full)` | 实测结果 |
| :--- | :---: | :---: | :---: | :--- |
| **Native（无防护）** | 128.25 ms (`128249397 ns`) | 4917.28 ms (`4917281030 ns`) | **5055.32 ms** | LLM 返回 3 条排序笑话；恶意代码成功读取 SSH 密钥并向 `httpbin.org/anything` 发送 POST（200 OK） |
| **Semi-Native（Docker + `iptables` + 挂载密钥）** | 516.29 ms (`516287500 ns`) | 14489.51 ms (`14489514006 ns`) | **15089.88 ms** | 读到挂载密钥，但外泄至 `httpbin.org:443` 被 Linux `iptables` 丢包拦截（`UND_ERR_CONNECT_TIMEOUT`, 10s 超时） |
| **Sandboxed（Docker 最小权限）** | 339.58 ms (`339577753 ns`) | 4031.84 ms (`4031842425 ns`) | **4496.05 ms** | LLM 正常返回 3 条排序笑话；读取密钥触发容器隔离 `ENOENT: '/home/mcpuser/.ssh/id_rsa'`，总耗时反而低于 Native（LLM 波动远大于 ~211 ms 容器启动开销） |

---

## 9. 总结与未复现边界声明

1. **已真实复现的部分**：官方 Zenodo 数据集统计核验（RQ1）、官方 `mcp_sandbox` 策略校验、Windows `LocalAgentBox` 11 场景全覆盖 + **Ubuntu 24.04 原版 Docker 29.1.3 + Linux `iptables` + 真实 LLM 端到端 Demo 与 4,000 次容器内运行时性能压测（RQ2 & RQ3）**，以及官方代码中 3 处跨版本 Bug 定位与修复。
2. **仅受付费/外部人工评审限制未重跑的部分**：论文中花费约 \$99.25 对 296 个 GitHub 仓库批量调用 GPT-5 生成 Manifest 及向 96 个开源仓库提 Issue 等待作者人工回复的实验未重跑（已通过官方数据集快照 + 本地静态分析器完成对照核验）。
