# 系统架构与安全设计

## 1. 架构总览

`lnwork_cas` 借鉴 `lsy_video_intelligence` 的轻量化高可靠单服务架构：

```mermaid
flowchart LR
    B[浏览器 / Vue 3 SPA] -->|HTTPS + SM2| T[Twisted Web Site]
    App[各业务系统后端] -->|CAS 3.0 /cas/p3/serviceValidate| T
    T -->|deferToThread| S[业务与协议服务层]
    S -->|SQLAlchemy 2.0 ORM| PG[(PostgreSQL)]
    BG[Twisted PeriodicJob] -->|定期清理过期票据/会话/验证码| PG
    S -.->|SLO Back-Channel POST| App
```

- **Web 层 (`src/lnwork_cas/web/`)**：Twisted `RootResource` 统一挂载 `/`（SPA 壳）、`/ui`（Vite 静态资源，资产长期强缓存、HTML `no-store`）、`/cas/*`（CAS 3.0 协议端点）和 `/api/*`（REST API）。阻塞型数据库与加密运算通过 `AsyncResource` 卸载至 Twisted 线程池，保证 reactor 事件循环始终响应。
- **数据层 (`src/lnwork_cas/db/`)**：SQLAlchemy 2.0 Declarative ORM，面向 PostgreSQL (`psycopg 3`) 设计，同时兼容 SQLite 用于本地开发与自动化测试。所有时间字段采用 `UTCDateTime` 类型统一存储 UTC 时间。
- **前端 (`frontend/`)**：Vue 3 + TypeScript + Vite + Element Plus + Pinia + Vue Router + `sm-crypto`，以单一 SPA 同时承载公开认证前台（`/login`、`/force-change-password`、`/portal`）和管理员控制台（`/admin/*`）。

## 2. 数据库表清单（PostgreSQL ORM）

| 表名 | 职责 |
| --- | --- |
| `cas_users` | 统一身份账号、密码哈希、动态临时密码标识与有效期、密码变更时间、失败次数与锁定截止时间、默认系统偏好 |
| `cas_password_histories` | 历史密码哈希记录，防止复用最近 N 次密码 |
| `cas_subsystems` | 接入业务系统白名单 (`cas_callback_url`)、默认落地页、SLO 回调地址、`app_secret` 摘要与授权到期时间 |
| `cas_subsystem_shortcuts` | 子系统门户快捷菜单入口 |
| `cas_sessions` | 统一 SSO 会话（TGC 摘要）与受限强制改密令牌 (`password_change`) |
| `cas_session_services` | 记录当前 SSO 会话已登录的业务系统与票据，用于 CAS 3.0 单点登出 (SLO) |
| `cas_service_tickets` | 短生命周期、单次原子消费的 `ST-...` 服务票据 |
| `cas_captcha_challenges` | 单次消费图形验证码挑战 |
| `cas_login_attempts` | 登录尝试记录（支撑 IP 滑动窗口限流） |
| `cas_system_configs` | 运行时安全策略与门户品牌配置（覆盖 `config.yml` 默认值） |
| `cas_audit_logs` | 登录认证、票据签发/校验、改密、动态重置、锁定/解锁及后台管理全量审计日志 |

## 3. 相比旧版 `lnwork_open` 的核心安全修复

1. **消除固定默认密码 `"88888888"`**：新建用户与重置密码一律生成高强度随机动态临时密码，并附带可配置有效期（默认 24 小时），仅展示一次，逾期失效，首次登录强制修改。
2. **修复首次登录强制改密绕过与会话漏洞**：强制改密场景不再下发完整 `CAS_TGC` Cookie，而是签发受限 `CHG-` 令牌，服务端严格拒绝该令牌访问门户、管理台或签发票据。
3. **修复票据 TTL 误用 7 天与非原子消费问题**：ST 票据独立控制短有效期（默认 120 秒），校验采用数据库条件更新 `UPDATE ... WHERE ticket=? AND consumed_at IS NULL` 实现并发原子单次消费。
4. **修复硬编码 SM2 公钥与 `gmssl` 缺失 SM3 校验漏洞**：前端启动时从 `/api/public/config` 动态拉取 SM2 公钥；服务端自行执行完整的 SM3 `C3` 完整性校验，防止密文篡改。
5. **消除子系统 `app_secret` 明文存储与泄露**：数据库仅保存 SHA-256 摘要，仅在创建或轮换密钥时单次返回明文。
6. **修复 CORS 通配符 `*`、缺少安全响应头及开放重定向**：默认关闭宽泛 CORS（仅白名单 Origin 生效），全站附加 `HttpOnly` / `SameSite=Lax` / `X-Frame-Options: DENY` / `X-Content-Type-Options: nosniff` / `Cache-Control: no-store`，所有 `service` 严格校验已注册白名单。
