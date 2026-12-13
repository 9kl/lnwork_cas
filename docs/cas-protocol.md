# CAS 3.0 协议与业务系统接入指南

`lnwork_cas` 遵循标准 **Apereo CAS 3.0** 协议路径规范。

## 1. 接入前置准备

管理员登录控制台 → **接入子系统** → 点击「新增子系统」，填写：
- **应用标识 (`app_code`)**：如 `erp-cloud`
- **CAS 回调白名单 URL (`cas_callback_url`)**：如 `https://erp.example.com/cas/callback`
- **单点登出 (SLO) 回调 URL（可选）**：如 `https://erp.example.com/cas/slo`
- **授权到期日期（可选）**

创建完成后请妥善保存仅展示一次的 `App Secret`。

## 2. 协议端点一览

| 端点 | 方法 | 说明 |
| --- | --- | --- |
| `/cas/login` | `GET` | 统一登录入口。参数：`service`（必填，须命中白名单）、`renew=true`（可选，强制重新登录）、`gateway=true`（可选，静默检查） |
| `/cas/p3/serviceValidate` | `GET` | **推荐**。CAS 3.0 票据校验（返回用户身份与完整属性）。参数：`service`、`ticket`、`format=XML\|JSON`（默认 `XML`） |
| `/cas/serviceValidate` | `GET` | CAS 2.0 票据校验（不含扩展属性）。参数：`service`、`ticket`、`format=XML\|JSON` |
| `/cas/validate` | `GET` | CAS 1.0 纯文本票据校验（返回 `yes\n<username>\n` 或 `no\n\n`） |
| `/cas/logout` | `GET` | 统一退出登录并触发已注册子系统的 SLO 回调。可选参数：`service`（登出后回跳白名单地址） |
| `/cas/authorized` | `POST` | 业务系统授权有效性查询。请求 JSON：`{"app_id": "...", "app_secret": "..."}` |

## 3. 登录与票据校验流程

1. 业务系统检测到用户未登录，将浏览器 302 重定向至：
   ```text
   https://<cas-host>/cas/login?service=https%3A%2F%2Ferp.example.com%2Fcas%2Fcallback
   ```
2. 用户认证通过（或已持有有效 `CAS_TGC` 会话）后，CAS 服务端 302 回调至：
   ```text
   https://erp.example.com/cas/callback?ticket=ST-xxxxxxxx
   ```
3. 业务系统后端立即向 CAS 服务端发起服务端到服务端校验（票据单次有效，默认 120 秒过期）：
   ```bash
   curl "https://<cas-host>/cas/p3/serviceValidate?service=https%3A%2F%2Ferp.example.com%2Fcas%2Fcallback&ticket=ST-xxxxxxxx&format=JSON"
   ```
4. 成功响应示例（`format=JSON`）：
   ```json
   {
     "serviceResponse": {
       "authenticationSuccess": {
         "user": "zhangsan",
         "attributes": {
           "userId": ["a1b2c3..."],
           "username": ["zhangsan"],
           "displayName": ["张三"],
           "phone": ["13800138000"],
           "email": ["zhangsan@example.com"],
           "department": ["研发部"],
           "jobTitle": ["工程师"],
           "isSuperAdmin": ["false"],
           "authenticationDate": ["2026-12-13T05:00:00+00:00"],
           "isFromNewLogin": ["false"],
           "passwordExpiresAt": ["2027-03-13T05:00:00+00:00"]
         }
       }
     }
   }
   ```
5. 失败响应示例：
   ```json
   {
     "serviceResponse": {
       "authenticationFailure": {
         "code": "INVALID_TICKET",
         "description": "Ticket 'ST-xxx' not recognized or already consumed."
       }
     }
   }
   ```

## 4. 单点登出 (SLO)

当用户访问 `/cas/logout` 或管理员在控制台强制下线会话时，CAS 服务端会向该会话登录过且开启 SLO 的业务系统异步发送标准 SAML `POST` 请求（`application/x-www-form-urlencoded`）：

```text
logoutRequest=<samlp:LogoutRequest ...><samlp:SessionIndex>ST-xxxxxxxx</samlp:SessionIndex></samlp:LogoutRequest>
```

业务系统可根据 `SessionIndex` 中的原始 `ST-...` 票据定位并销毁对应本地会话。

## 5. 子系统授权状态校验 (`POST /cas/authorized`)

```json
// Request
{"app_id": "erp-cloud", "app_secret": "cas_sec_..."}

// Response (HTTP 200)
{"status": "success", "authorized": 1, "expiration_ts": 1893455999, "message": "服务正常"}
```
`authorized` 取值含义：`1` 正常，`0` 已到期，`-1` 已禁用或凭据错误。
