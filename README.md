# 财务月结关账与调整分录系统 (MVP)

## 项目概述

这是一个财务月结关账与调整分录系统的 MVP 版本，实现了一个组织、一个会计期间的完整关账闭环流程。

## 核心功能闭环

```
创建期间 → 发起预检查 → 处理/确认异常 → 执行关账 → 提交调整分录 → 查看关账报告
     ↓              ↓               ↓               ↓              ↓
   open         checking      ready_to_close      closed      (closed后仅追加)
```

## 技术栈

- **后端框架**: FastAPI (Python 3.11)
- **数据库**: PostgreSQL 15
- **ORM**: SQLAlchemy 2.0 (Async)
- **数据库迁移**: Alembic
- **认证**: JWT (python-jose)
- **容器化**: Docker

## 快速启动

### Docker 方式

```bash
# 1. 构建镜像
docker build -t financial-closing .

# 2. 启动容器 (自动创建数据库、运行迁移、导入种子数据、启动服务)
docker run -d -p 18051:8000 --name docker-question-051 financial-closing

# 3. 等待服务就绪 (约 30 秒)

# 4. 健康检查
curl -fsS http://127.0.0.1:18051/health

# 5. 访问 API 文档
# 打开浏览器访问: http://127.0.0.1:18051/docs

# 6. 停止服务
docker stop docker-question-051 && docker rm docker-question-051
```

## 测试账号

系统启动后自动创建以下测试账号：

| 用户名 | 密码 | 角色 | 说明 |
|--------|------|------|------|
| `accountant` | `accountant123` | 会计 | 张会计 |
| `manager` | `manager123` | 财务经理 | 李经理（可关账） |
| `auditor` | `auditor123` | 审计 | 王审计（只读） |
| `admin` | `admin123` | 管理员 | 赵管理员 |

## API 接口

### 1. 登录

```http
POST /api/v1/auth/login
Content-Type: application/json

{
    "username": "accountant",
    "password": "accountant123"
}

Response:
{
    "access_token": "eyJhbGciOiJIUzI1NiIs...",
    "token_type": "bearer"
}
```

### 2. 创建会计期间

```http
POST /api/v1/periods/
Authorization: Bearer <token>
Content-Type: application/json

{
    "period_year": 2026,
    "period_month": 5,
    "name": "2026年5月"
}
```

### 3. 配置/查看默认检查项

```http
GET /api/v1/check-items/
Authorization: Bearer <token>
```

### 4. 发起预检查

```http
POST /api/v1/checks/start/{period_id}
Authorization: Bearer <token>
```

### 5. 查看检查结果

```http
GET /api/v1/checks/results/{batch_id}
Authorization: Bearer <token>
```

### 6. 确认异常已处理

```http
POST /api/v1/checks/confirm-anomaly
Authorization: Bearer <token>
Content-Type: application/json

{
    "check_result_id": 1,
    "note": "已与业务部门确认，此异常不影响关账"
}
```

### 7. 执行关账

```http
POST /api/v1/closing/execute/{period_id}
Authorization: Bearer <manager_token>
```

### 8. 提交调整分录

```http
POST /api/v1/adjustments/{period_id}
Authorization: Bearer <token>
Content-Type: application/json

{
    "description": "补提上月折旧",
    "account_code": "1602",
    "account_name": "累计折旧",
    "debit_amount": 5000,
    "credit_amount": 5000
}
```

### 9. 关账报告

```http
GET /api/v1/reports/{period_id}
Authorization: Bearer <token>
```

### 10. 审计日志查询

```http
GET /api/v1/audit-logs/
Authorization: Bearer <token>
```

## API 文档

启动服务后访问：
- Swagger UI: http://127.0.0.1:18051/docs
- ReDoc: http://127.0.0.1:18051/redoc
- OpenAPI JSON: http://127.0.0.1:18051/openapi.json
