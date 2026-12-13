# lnwork_cas — 领数云统一身份认证服务端 (CAS 3.0)

`lnwork_cas` 是面向多业务系统统一单点登录（SSO）重新设计的标准化 **CAS 3.0** 身份认证中心。采用 **Twisted + SQLAlchemy 2.0 ORM (PostgreSQL) + 单一 Vue 3 SPA** 架构，零 Redis 依赖，全面升级账号密码全生命周期安全能力。

## 核心特性

- **标准 CAS 3.0 协议**：支持 `/cas/login`（含 `service` 白名单校验、`renew`、`gateway`）、`/cas/p3/serviceValidate`（XML & `format=JSON` 含用户属性）、`/cas/serviceValidate`（CAS 2.0）、`/cas/validate`（CAS 1.0）、`/cas/logout`（单点登出 SLO 反向通知）以及 `/cas/authorized`（子系统 `app_id` / `app_secret` 授权校验）。
- **全面安全升级**：
  - **动态临时密码**：新建用户 / 重置密码自动生成高强度随机一次性密码并具备可配置有效期（默认 24 小时），弹窗仅明文展示一次，首次登录强制改密，逾期自动失效。
  - **密码有效期治理**：支持配置密码最长有效期（默认 90 天）、临期提前提醒（默认 14 天）以及到期强制改密；禁止复用最近 N 次历史密码；禁止密码包含账号名。
  - **受限改密令牌**：处于首次登录、动态临时密码或密码过期状态时，仅签发受限 `CHG-` 令牌用于修改密码，无法访问门户、后台或签发 CAS 业务票据。
  - **国密 SM2 传输保护**：后端通过 `/api/public/config` 动态下发 SM2 公钥（无硬编码），前端 `sm-crypto` C1C3C2 加密传输，服务端执行完整 **SM3 完整性标签 (C3) 校验**。
  - **防爆破与原子性防护**：连续失败阶梯触发图形验证码与账号锁定、IP 滑动窗口限流、常量时间密码比对、票据原子单次消费防重放、修改密码/停用账号即时注销全部在线会话。
- **纯 PostgreSQL 持久化**：基于 SQLAlchemy 2.0 Declarative ORM，统一持久化用户、历史密码、子系统、快捷菜单、SSO 会话、ST 票据、图形验证码与安全审计日志；Twisted 独立后台线程定期清理过期记录，无需额外部署 Redis。
- **单一 Vue 3 SPA 前后端一体化**：统一承载「登录页 / 强制改密页 / 统一应用门户」与「深色专业管理控制台」，编译产物直接内嵌至 `src/lnwork_cas/web/ui`。

## 快速启动

### 1. 初始化环境与配置

```powershell
# 安装 Python 依赖
uv sync

# 构建 Vue 3 前端
cd frontend
npm install
npm run build
cd ..

# 生成本地配置（自动填入随机 session_secret 与 SM2 密钥对）
uv run lnwork-cas --init-config config.local.yml
```

编辑 `config.local.yml`，配置 PostgreSQL 连接串：

```yaml
database:
  url: postgresql+psycopg://postgres:your_password@127.0.0.1:5432/lnwork_cas
```

### 2. 启动服务

```powershell
uv run lnwork-cas --config config.local.yml
# 或使用快捷脚本
.\run.ps1
```

默认监听 `http://127.0.0.1:8443`：
- 统一认证门户与管理台：`http://127.0.0.1:8443/`
- CAS 3.0 登录入口：`http://127.0.0.1:8443/cas/login?service=<已注册回调URL>`
- 首次启动若未设置 `auth.admin_password`，控制台将打印自动生成的一次性管理员动态临时密码。

### 3. 运行自动化测试

```powershell
uv run pytest -v
```

### 4. 静态资源与多主题部署（Nginx 代理示例）

背景图/MP4 与图标采用**零上传目录托管**方案，部署人员直接放入 `data/assets/backgrounds/` 与 `data/assets/icons/`，在管理台「安全策略与配置」及「接入子系统」点选即可（数据库仅保存文件名）。生产环境可用 Nginx 直接代理静态目录：

```nginx
location /assets/ {
    alias /app/data/assets/;
    autoindex off;
    add_header X-Content-Type-Options nosniff;
    add_header Cache-Control "public, max-age=3600";
}
```

## 文档

- [部署与运维手册](docs/deployment.md)
- [系统架构与安全设计](docs/architecture.md)
- [CAS 3.0 协议与业务系统接入指南](docs/cas-protocol.md)
