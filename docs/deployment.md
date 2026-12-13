# lnwork_cas 部署与运维手册

本文档面向运维与部署人员，覆盖 **领数云统一身份认证服务端 (`lnwork_cas`, CAS 3.0)** 的生产环境部署、PostgreSQL 初始化、Nginx 反向代理、多主题静态资源托管、Windows EXE / Wheel / Docker 多形态上线及 LSYODS 构建规范。

---

## 1. 部署架构与前置要求

### 1.1 推荐拓扑

```text
用户浏览器 / 业务系统后端
        │  HTTPS (443)
        ▼
  ┌───────────┐   /assets/* 直接代理本地磁盘 (backgrounds / icons)
  │   Nginx   ├───────────────────────────────────────────────────────┐
  └─────┬─────┘                                                       ▼
        │  HTTP 127.0.0.1:8443 (透传 X-Forwarded-For / X-Forwarded-Proto)
        ▼                                                     /app/data/assets/
  ┌──────────────┐
  │  lnwork_cas  │  Twisted + 内嵌 Vue 3 SPA（零 Redis 依赖）
  └──────┬───────┘
         │  SQLAlchemy 2.0 + psycopg 3
         ▼
  ┌──────────────┐
  │ PostgreSQL   │  用户 / 子系统 / 会话(TGC) / 票据(ST) / 验证码 / 审计日志
  └──────────────┘
```

### 1.2 基础环境要求

| 组件 | 最低要求 | 说明 |
| --- | --- | --- |
| 操作系统 | Linux (Ubuntu 22.04 / Debian 12 / Rocky 9) 或 Windows Server 2019+ | 支持 x86_64 / ARM64 |
| 数据库 | PostgreSQL 14+（本地测试可用 SQLite） | 无需 Redis，所有会话与票据均在库内原子管理 |
| 运行时 | Python 3.10+（EXE 或 Docker 形态无需宿主机安装 Python） | 推荐 Python 3.10（与 LSYODS 构建目标一致） |
| 反向代理 | Nginx 1.20+ | 负责 HTTPS 终止、`/assets/` 静态代理与真实客户端 IP 透传 |
| 开放端口 | 应用默认 `8443`（建议仅监听内网，由 Nginx 暴露 `443`） | 可在 `config.yml` 或 `LNWORK_CAS_PORT` 调整 |

---

## 2. PostgreSQL 数据库初始化

首次部署前在 PostgreSQL 中创建独立数据库与专用账号：

```sql
CREATE USER lnwork_cas WITH PASSWORD '请替换为强密码';
CREATE DATABASE lnwork_cas OWNER lnwork_cas ENCODING 'UTF8';
GRANT ALL PRIVILEGES ON DATABASE lnwork_cas TO lnwork_cas;
```

> 应用首次启动时会自动通过 SQLAlchemy 2.0 创建全部数据表（`cas_users`、`cas_password_history`、`cas_subsystems`、`cas_subsystem_shortcuts`、`cas_sessions`、`cas_session_services`、`cas_service_tickets`、`cas_captcha_challenges`、`cas_login_attempts`、`cas_audit_logs`、`cas_system_configs`），无需手工执行 DDL。

---

## 3. 配置文件与环境变量

### 3.1 一键生成生产配置模板

运行 `--init-config` 会自动生成包含随机 64 位 `session_secret` 与全新国密 SM2 公私钥对的配置文件（若目标文件已存在则拒绝覆盖）：

```bash
# Wheel / 源码方式
lnwork-cas --init-config /etc/lnwork_cas/config.yml
# 或 Windows EXE 方式
.\lnwork_cas.exe --init-config .\config.local.yml
```

如需单独重新生成一对 SM2 密钥，可执行：

```bash
lnwork-cas --generate-sm2-key
```

### 3.2 生产必改配置项

编辑生成的 `config.yml`：

```yaml
server:
  host: 127.0.0.1             # 置于 Nginx 后方时建议仅监听本机回环
  web_port: 8443
  cookie_secure: true         # 生产 HTTPS 环境务必设为 true
  trusted_proxy_hops: 1       # 前方经过 1 层 Nginx 反代时设为 1；直连设为 0
  cors_allowed_origins: []    # 同源部署留空即可

database:
  url: postgresql+psycopg://lnwork_cas:强密码@127.0.0.1:5432/lnwork_cas
  pool_size: 15
  max_overflow: 10
  pool_recycle: 1800

auth:
  session_secret: "<--init-config 自动生成的 64 字符十六进制密钥>"
  admin_username: admin
  admin_password: ""          # 留空：首次启动自动生成一次性随机临时密码并打印到日志
  admin_must_change_password: true

sm2:
  enabled: true
  private_key: "<--init-config 自动生成的 64 位十六进制私钥>"
  public_key: "<--init-config 自动生成的 128 位十六进制公钥>"

assets:
  dir: /opt/lnwork_cas/data/assets
  url_prefix: /assets
```

### 3.3 支持的环境变量覆盖（优先级高于 YAML）

| 环境变量 | 对应配置项 | 说明 |
| --- | --- | --- |
| `LNWORK_CAS_HOST` | `server.host` | 监听地址 |
| `LNWORK_CAS_PORT` | `server.web_port` | 监听端口 |
| `LNWORK_CAS_COOKIE_SECURE` | `server.cookie_secure` | `true` / `false` |
| `LNWORK_CAS_DATABASE_URL` | `database.url` | PostgreSQL 连接串 |
| `LNWORK_CAS_SESSION_SECRET` | `auth.session_secret` | 会话签名密钥（≥ 32 字符） |
| `LNWORK_CAS_ADMIN_PASSWORD` | `auth.admin_password` | 初始超管密码（仅首次建库时有效） |
| `LNWORK_CAS_SM2_PRIVATE_KEY` | `sm2.private_key` | 国密 SM2 私钥 |
| `LNWORK_CAS_SM2_PUBLIC_KEY` | `sm2.public_key` | 国密 SM2 公钥 |
| `LNWORK_CAS_ASSETS_DIR` | `assets.dir` | 静态资源根目录 |

---

## 4. 四种部署形态

### 4.1 方式 A：Windows EXE 部署（LSYODS Windows EXE 产物）

1. 从 LSYODS 下载并解压 `lnwork_cas` Windows 构建包（例如解压至 `D:\lnwork_cas\`）。
2. 初始化配置并按第 3.2 节修改数据库连接串：
   ```powershell
   cd D:\lnwork_cas
   .\lnwork_cas.exe --init-config .\config.local.yml
   ```
3. 将主题背景与图标放入 `D:\lnwork_cas\data\assets\backgrounds\` 和 `D:\lnwork_cas\data\assets\icons\`。
4. 前台试运行并记录控制台输出的初始管理员动态临时密码：
   ```powershell
   .\lnwork_cas.exe --config .\config.local.yml
   ```
5. 使用 NSSM 或 Windows 服务注册为常驻后台服务：
   ```powershell
   nssm install lnwork_cas "D:\lnwork_cas\lnwork_cas.exe" "--config D:\lnwork_cas\config.local.yml"
   nssm set lnwork_cas AppDirectory "D:\lnwork_cas"
   nssm set lnwork_cas AppStdout "D:\lnwork_cas\logs\stdout.log"
   nssm set lnwork_cas AppStderr "D:\lnwork_cas\logs\stderr.log"
   nssm start lnwork_cas
   ```

### 4.2 方式 B：Python Wheel + systemd 部署（Linux 推荐）

1. 创建隔离运行环境并安装 LSYODS 构建的 Wheel（普通或 Cython 编译包）：
   ```bash
   sudo mkdir -p /opt/lnwork_cas/data/assets/{backgrounds,icons} /etc/lnwork_cas /var/log/lnwork_cas
   python3.10 -m venv /opt/lnwork_cas/.venv
   /opt/lnwork_cas/.venv/bin/pip install --no-cache-dir lnwork_cas-1.0.0-*.whl
   /opt/lnwork_cas/.venv/bin/lnwork-cas --init-config /etc/lnwork_cas/config.yml
   ```
2. 创建 systemd 服务 `/etc/systemd/system/lnwork-cas.service`：
   ```ini
   [Unit]
   Description=lnwork_cas CAS 3.0 Unified Authentication Server
   After=network.target postgresql.service

   [Service]
   Type=simple
   User=lnwork
   Group=lnwork
   WorkingDirectory=/opt/lnwork_cas
   ExecStart=/opt/lnwork_cas/.venv/bin/lnwork-cas --config /etc/lnwork_cas/config.yml
   Restart=always
   RestartSec=5
   StandardOutput=journal
   StandardError=journal

   [Install]
   WantedBy=multi-user.target
   ```
3. 启动并设为开机自启：
   ```bash
   sudo useradd -r -s /sbin/nologin lnwork
   sudo chown -R lnwork:lnwork /opt/lnwork_cas /etc/lnwork_cas /var/log/lnwork_cas
   sudo chmod 600 /etc/lnwork_cas/config.yml
   sudo systemctl daemon-reload
   sudo systemctl enable --now lnwork-cas
   sudo journalctl -u lnwork-cas -f
   ```

### 4.3 方式 C：Docker 容器部署（LSYODS Docker Image 产物）

```yaml
# docker-compose.yml
services:
  lnwork-cas:
    image: <registry>/lnwork_cas:1.0.0
    container_name: lnwork-cas
    restart: unless-stopped
    ports:
      - "127.0.0.1:8443:8443"
    volumes:
      - ./config:/config
      - ./data:/app/data
    environment:
      LNWORK_CAS_DATABASE_URL: "postgresql+psycopg://lnwork_cas:强密码@pg-host:5432/lnwork_cas"
      LNWORK_CAS_COOKIE_SECURE: "true"
      LNWORK_CAS_ASSETS_DIR: "/app/data/assets"
```

```bash
docker compose up -d
docker compose logs -f lnwork-cas
```

### 4.4 方式 D：源码构建部署（内网开发 / 调试）

```bash
uv sync
cd frontend && npm ci && npm run build && cd ..
uv run lnwork-cas --init-config config.local.yml
uv run lnwork-cas --config config.local.yml
```

---

## 5. Nginx 反向代理参考配置

生产环境建议由 Nginx 统一终止 HTTPS，并直接代理 `/assets/` 静态资源目录（减轻应用线程负载并天然支持 MP4 视频 Range 拖动与缓存）：

```nginx
server {
    listen 80;
    server_name sso.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name sso.example.com;

    ssl_certificate     /etc/nginx/certs/sso.example.com.pem;
    ssl_certificate_key /etc/nginx/certs/sso.example.com.key;
    ssl_protocols       TLSv1.2 TLSv1.3;

    # 静态背景图 / 实景 MP4 视频 / 子系统图标（零上传目录托管）
    location /assets/ {
        alias /opt/lnwork_cas/data/assets/;
        autoindex off;
        add_header X-Content-Type-Options nosniff;
        add_header Cache-Control "public, max-age=3600";
    }

    # Vite 带哈希前端静态资源长缓存
    location /ui/assets/ {
        proxy_pass http://127.0.0.1:8443;
        proxy_set_header Host $host;
        add_header Cache-Control "public, max-age=31536000, immutable";
    }

    # CAS 3.0 协议与 REST API 及 SPA 入口（首页 HTML 禁用缓存，确保主题无闪烁实时切换）
    location / {
        proxy_pass http://127.0.0.1:8443;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60s;
    }
}
```

> **重要提醒**：`X-Forwarded-For` 透传层数须与 `config.yml` 中的 `server.trusted_proxy_hops` 一致（单层 Nginx 填 `1`），否则 IP 限流与登录审计日志将无法记录真实客户端 IP。

---

## 6. 多主题与静态资源托管运维

系统采用**零上传目录托管**设计，数据库仅保存纯文件名，后端自动拼接 `/assets/<category>/<filename>?v=<mtime>` 实现热更新防缓存：

```text
data/assets/
├── backgrounds/   # 登录页与门户页自定义背景（支持 .png/.jpg/.jpeg/.webp/.gif/.mp4/.webm）
└── icons/         # 子系统与快捷菜单图标（支持 .png/.jpg/.jpeg/.webp/.gif/.ico，全部主题共用）
```

- **安全约束**：禁止 `.svg`（防 XSS）与路径穿越（`..`、`/`、`\`），Twisted 内置静态资源服务器同样禁用目录浏览（访问目录返回 `403`）。
- **内置三套差异化布局主题**（在管理台「安全策略与配置」一键切换，登录页与门户页同步生效，首页 SSR 注入配置零闪烁）：
  1. `dark-tech`（深蓝科技风）：互动星网科技登录页 + 顶部搜索与卡片网格门户（快捷菜单默认收起点击展开）；
  2. `zitonggou`（梓桐沟水库主题）：Antigravity 交互粒子登录页 + 全屏航拍视频背景、透明液态玻璃大卡片与底部快捷坞；
  3. `light-enterprise`（政企清爽浅色风）：双栏 3D 安全盾展示登录页 + 左侧个人档案栏与右侧横向工作台门户。
- **梓桐沟主题素材一键初始化**（如客户部署需要）：
  ```bash
  uv run python scripts/download_zitonggou_assets.py
  uv run python scripts/generate_subsystem_icons.py
  uv run python scripts/generate_shortcut_icons.py
  uv run python scripts/apply_zitonggou_theme.py --config config.local.yml
  ```

---

## 7. 上线后安全核查清单

1. **检查健康接口**：`curl -s https://sso.example.com/api/health` 返回 `{"code": 200, "data": {"status": "ok"}}`。
2. **首次登录修改超管密码**：使用启动日志打印的一次性动态临时密码登录 `admin`，完成强密码更新。
3. **核对运行时策略**（管理台「安全策略与配置」，实时生效无需重启）：
   - 密码有效期（默认 90 天）、临期提醒（默认 14 天）、历史密码防复用（默认 5 次）；
   - 动态临时密码有效期（默认 24 小时）、验证码阈值（默认 3 次）、账号锁定阈值（默认 5 次 / 30 分钟）；
   - 接口单 IP 每分钟限流阈值（登录 10 次、验证码 20 次、改密 10 次、授权校验 60 次）；
   - SSO 会话时长（默认普通 24 小时 / 记住登录 7 天）、ST 票据有效期（默认 120 秒）。
4. **配置业务子系统白名单**：在管理台「接入子系统」登记各业务系统的 `cas_callback_url`、`slo_url` 与有效期，未在白名单内的 `service` 将被 `/cas/login` 拒绝。
5. **备份策略**：定期对 PostgreSQL 执行 `pg_dump` 逻辑备份，并同步备份 `config.yml`（含 SM2 私钥与 `session_secret`）及 `data/assets/` 目录。

---

## 8. LSYODS 自动化构建说明

项目已内置完整的 LSYODS 构建入口（[setup.py](../setup.py)、[pyproject.toml](../pyproject.toml)、[lnwork_cas.spec](../lnwork_cas.spec)、[bootstrap.py](../bootstrap.py)、[Dockerfile](../Dockerfile)、[.dockerignore](../.dockerignore)）：

- **普通 Wheel**：`LSYODS_BUILD_CYTHONIZE=0` → 生成 `lnwork_cas-<version>-py3-none-any.whl`
- **Cython 编译 Wheel**：`LSYODS_BUILD_CYTHONIZE=1` → 编译全部 25 个核心实现模块为 `.pyd`（Windows）或 `.so`（Linux），不携带已编译模块的 `.py` 源码与调试符号
- **Windows EXE**：基于 `lnwork_cas.spec`（支持普通与 Cython 模式），自动收集依赖与前端静态资源
- **Docker Image**：在 LSYODS Build Plan 中启用 Prebuild Wheel（可选勾选 Cython），配合多阶段 `Dockerfile` 自动编译前端 SPA 并打包运行镜像
