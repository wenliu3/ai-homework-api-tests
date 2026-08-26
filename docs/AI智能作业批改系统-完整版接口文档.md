# AI 智能作业批改系统——接口测试完整文档（重写版）

> 项目：[https://github.com/wenliu3/ai-smart-homework-review](https://github.com/wenliu3/ai-smart-homework-review)  
> 源码基准：`main` 分支，提交 [`8ac2f28c9bb76b581737fdea9306304f9cac80d2`](https://github.com/wenliu3/ai-smart-homework-review/commit/8ac2f28c9bb76b581737fdea9306304f9cac80d2)（2026-08-24）  
> 核对范围：FastAPI 路由、Pydantic 请求模型、CRUD 实际取参、前端 `src/api` 与页面调用。  
> 对外入口：**111 条 FastAPI 路由 + 1 个 `/uploads/*` 静态文件入口 = 112 项**。  
> 用途：Postman、Apifox、pytest + requests、Excel 数据驱动接口测试。

---

## 1. 本版先说清楚的结论

1. **系统不开放自行注册。** `POST /api/v1/auth/register` 已从后端和前端删除；把它测成 404 才符合当前需求。
2. 管理员页面“新增用户”对应 `POST /api/users`。前端的 `confirmPassword` 只用于表单比较，**不会发送**；该接口请求体也没有 `confirmPassword`。
3. `studentId` 不是对所有角色都必填：`role=student` 时前端和后端都必填；`teacher/superadmin` 不要求，且后端会清空非学生的学号。
4. 当前后端端口默认 `83`，完整 API 根地址为 `http://localhost:83/api`；Swagger 为 `http://localhost:83/api/docs`。
5. 除文件流和 SSE 外，成功响应统一包在 `{code,data,message}` 中；前端 axios 拦截器已经自动取出 `data`，但 requests/Postman 看到的是完整三层结构。
6. 本文只把**后端实际生效**的 Query 参数列为支持项；前端声明但后端忽略的字段放在第 10 节，不会伪装成可用参数。

### 1.1 旧文档与当前代码的数量差异

旧文档基于上一提交统计 129 条路由。当前提交实际删除了 19 条旧/重复/占位路由，又新增 1 条模板下载路由，因此 FastAPI 装饰器路由为 `129 - 19 + 1 = 111`。仓库审计报告文字里写“删除 18 条”属于计数笔误；源码计数和本文件逐条清单均为 111。

### 1.2 已删除接口：不要再写成功用例

| 接口 | 当前预期 | 替代方式 |
|---|---:|---|
| `POST /api/v1/auth/register` | 404 | 管理员 `POST /api/users` 或批量导入 |
| `POST /api/auth/login` | 404 | `POST /api/v1/auth/login` |
| `POST /api/auth/register` | 404 | 无自行注册 |
| `POST /api/v1/auth/forgot-password` | 404 | 联系管理员重置 |
| `POST /api/v1/auth/reset-password` | 404 | 管理员重置密码 |
| `GET /api/users/profile` | 404 | `GET /api/v1/auth/profile` |
| `PUT /api/users/profile` | 404 | 当前无个人资料编辑接口 |
| `PUT /api/users/password` | 404 | `PUT /api/v1/auth/password` |
| `PATCH /api/users/{id}/password` | 404 | `POST /api/users/{id}/reset-password` |
| `GET /api/teacher/dashboard/performance-summary` | 404 | 已删除空占位接口 |
| `GET /api/teacher/dashboard/quick-actions` | 404 | 已删除空占位接口 |
| `GET /api/student/dashboard/learning-progress` | 404 | 已删除空占位接口 |
| `GET /api/student/dashboard/achievements` | 404 | 已删除空占位接口 |
| `GET /api/student/dashboard/study-recommendations` | 404 | 已删除空占位接口 |
| `GET /api/permissions/user-roles/users/{id}/roles` | 404 | 一次调用 `/resources` |
| `GET /api/permissions/user-roles/users/{id}/menus` | 404 | 一次调用 `/resources` |
| `GET /api/permissions/user-roles/users/{id}/permissions` | 404 | 一次调用 `/resources` |
| `GET /api/permissions/roles/{id}` | 404 | `/{id}/with-menus` |
| `PUT /api/permissions/roles/{id}/menus` | 404 | 角色创建/更新 body 直接带 menuIds |

---

## 2. 基础约定

### 2.1 地址与认证

| 项目 | 值 |
|---|---|
| 后端直连 | `http://localhost:83` |
| API 根地址 | `http://localhost:83/api` |
| Swagger | `http://localhost:83/api/docs` |
| 静态附件 | `http://localhost:83/uploads/{saved_name}`（没有 `/api`） |
| 认证头 | `Authorization: Bearer {{token}}` |
| Access Token 默认有效期 | 7200 秒 |
| Refresh Token 默认有效期 | 604800 秒 |

角色值固定使用：`student`、`teacher`、`superadmin`。登录校验还会检查账号状态：`inactive` 返回账号禁用，`locked` 返回账号锁定。

#### 2.1.1 常用请求头对象

在 Excel 的 `headers` 列、Postman 或 requests 中，受保护的普通 JSON 接口可写成：

```json
{
  "Authorization": "Bearer {{token}}",
  "Content-Type": "application/json"
}
```

登录、刷新 Token 等公开接口不传 `Authorization`。使用 requests 的 `json=` 时会自动添加 `application/json`；使用 `files=` 时会自动生成带 boundary 的 `multipart/form-data`，这时不要手动填写 `Content-Type`。

### 2.2 参数位置与 requests 写法

| 参数位置 | requests 写法 | 例子 |
|---|---|---|
| 请求头 | `headers={...}` | `headers={'Authorization':'Bearer token'}` |
| Path | 替换 URL 占位符 | `f'/users/{user_id}'` |
| Query | `params={...}` | `params={'page':1}` |
| JSON | `json={...}` | `json={'name':'测试'}` |
| 表单 | `data={...}` | `data={'passRate':80}` |
| 文件 | `files={...}` 或同名元组列表 | `files=[('files',(...))]` |
| 文件下载 | 读取 `response.content` | XLSX/PDF/图片 |
| SSE | `stream=True` 后逐行读取 | 助手流式接口 |

### 2.3 成功与错误响应

普通成功响应：

```json
{"code": 200, "data": {}, "message": "操作成功"}
```

常见错误：

| HTTP | 业务码 | 含义 |
|---:|---:|---|
| 400 | `10008` | 当前密码错误或两次新密码不一致 |
| 400 | `10011` | 参数/业务状态不允许 |
| 401 | `10002` | Token 过期或无效 |
| 401 | `10003` | 缺少 Token、用户不存在或账号密码错误 |
| 401 | `10004` | Refresh Token 无效或过期 |
| 401 | `10005` | 账号禁用 |
| 401 | `10006` | 账号锁定 |
| 403 | `10007` | 角色或资源归属不足 |
| 404 | `10015` | 资源不存在 |
| 409 | `10009` | 唯一字段冲突 |
| 422 | `10001` | FastAPI/Pydantic 校验失败 |
| 500 | `10000` | 服务器内部错误 |

文件/SSE 例外：下载和预览接口可能直接返回二进制，不套统一 JSON；SSE 返回 `text/event-stream`。

---

## 3. 路由统计

| 模块 | FastAPI 路由数 |
|---|---:|
| 认证 | 6 |
| 用户管理 | 8 |
| 班级 | 11 |
| 作业 | 13 |
| 提交 | 4 |
| 教师批改 | 3 |
| 看板 | 7 |
| 菜单与角色权限 | 11 |
| AI 模型 | 9 |
| AI 批改规则 | 8 |
| 文件 | 4 |
| 模板 | 1 |
| 查重 | 5 |
| 操作日志 | 1 |
| 新版多角色助手 | 15 |
| 旧版教师助手 | 5 |
| `/uploads/*` 静态入口 | 1 |
| **合计** | **112** |

---

## 4. 请求体模型数据字典

下列“必填”按当前后端 Schema 判断；条件必填和 CRUD 额外规则写在模型说明中。

### 4.1 `LoginRequest`

> 账号字段可填用户名、邮箱或学号。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `usernameOrEmailOrStudentId` | `str` | 是 | — | — |
| `password` | `str` | 是 | — | — |

示例：

```json
{
  "usernameOrEmailOrStudentId": "student001",
  "password": "Test@123456"
}
```

### 4.2 `RefreshTokenRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `refreshToken` | `str` | 是 | — | — |

示例：

```json
{
  "refreshToken": "{{refresh_token}}"
}
```

### 4.3 `ChangePasswordRequest`

> newPassword 必须与 confirmPassword 相同；当前后端 Schema 没有限制最短长度。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `currentPassword` | `str` | 是 | — | — |
| `newPassword` | `str` | 是 | — | — |
| `confirmPassword` | `str` | 是 | — | — |

示例：

```json
{
  "currentPassword": "Old@123456",
  "newPassword": "New@123456",
  "confirmPassword": "New@123456"
}
```

### 4.4 `UserCreate`

> role=student 时 studentId 为业务必填，后端已校验；非学生角色会清空 studentId。email 必须匹配 `^[^\s@]+@[^\s@]+\.[^\s@]+$`，phone（非空时）必须匹配 `^1[3-9]\d{9}$`；username、email、studentId 均需唯一。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `username` | `str` | 是 | — | 最短2；最长20 |
| `email` | `str` | 是 | — | 最长128 |
| `password` | `str` | 是 | — | 最短6 |
| `name` | `str` | 是 | — | 最短1；最长64 |
| `role` | `UserRole` | 否 | "student" | 可选值 student / teacher / superadmin |
| `studentId` | `str \| None` | 否 | null | 最长64 |
| `phone` | `str \| None` | 否 | null | 最长32 |
| `status` | `UserStatus` | 否 | "active" | 可选值 active / inactive / locked |
| `mustChangePassword` | `bool` | 否 | false | — |

示例：

```json
{
  "username": "student002",
  "email": "student002@example.com",
  "password": "Test@123456",
  "name": "测试学生2",
  "role": "student",
  "studentId": "20260002",
  "phone": "13800000002",
  "status": "active",
  "mustChangePassword": false
}
```

### 4.5 `UserUpdate`

> 全部字段可选；改为 student 时最终必须有 studentId；改为非 student 时后端清空学号。email 必须匹配 `^[^\s@]+@[^\s@]+\.[^\s@]+$`，phone（非空时）必须匹配 `^1[3-9]\d{9}$`；username、email、studentId 均需唯一。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | 最短1；最长64 |
| `email` | `str \| None` | 否 | null | 最长128 |
| `role` | `UserRole \| None` | 否 | null | 可选值 student / teacher / superadmin |
| `status` | `UserStatus \| None` | 否 | null | 可选值 active / inactive / locked |
| `studentId` | `str \| None` | 否 | null | 最长64 |
| `phone` | `str \| None` | 否 | null | 最长32 |
| `avatar` | `str \| None` | 否 | null | 最长512 |
| `password` | `str \| None` | 否 | null | 最短6 |

示例：

```json
{
  "name": "修改后的姓名",
  "email": "student002_new@example.com",
  "role": "student",
  "studentId": "20260002",
  "phone": "13900000002",
  "status": "active"
}
```

### 4.6 `ResetUserPasswordRequest`

> 不传 newPassword 时使用 DEFAULT_PASSWORD（默认 123456789），重置后 mustChangePassword=true。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `newPassword` | `str \| None` | 否 | null | 最短6 |

示例：

```json
{
  "newPassword": "New@123456"
}
```

### 4.7 `BatchDeleteRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `userIds` | `list[str]` | 是 | — | — |

示例：

```json
{
  "userIds": []
}
```

### 4.8 `ClassCreate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | — | — |
| `description` | `str` | 否 | "" | — |
| `code` | `str \| None` | 否 | null | — |
| `maxStudents` | `int` | 否 | 200 | — |
| `teacherId` | `int \| None` | 否 | null | — |

示例：

```json
{
  "name": "测试学生",
  "description": "接口测试数据",
  "maxStudents": 50
}
```

### 4.9 `ClassUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |
| `description` | `str \| None` | 否 | null | — |
| `maxStudents` | `int \| None` | 否 | null | — |
| `teacherId` | `int \| None` | 否 | null | — |
| `status` | `str \| None` | 否 | null | — |

示例：

```json
{
  "name": "软件测试2班",
  "description": "更新班级说明",
  "maxStudents": 60,
  "status": "active"
}
```

### 4.10 `AddStudentsRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `studentIds` | `list[str]` | 是 | — | — |

示例：

```json
{
  "studentIds": [
    "3",
    "4"
  ]
}
```

### 4.11 `JoinClassRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `code` | `str` | 是 | — | — |

示例：

```json
{
  "code": "ABC123"
}
```

### 4.12 `UpdateStudentStatusRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `studentIds` | `list[str]` | 是 | — | — |
| `status` | `str` | 是 | — | — |

示例：

```json
{
  "studentIds": [
    "3",
    "4"
  ],
  "status": "active"
}
```

### 4.13 `AssignmentCreate`

> classes 是班级 ID 字符串数组；日期为 ISO 8601。当前未校验起止时间先后和班级归属。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 是 | — | — |
| `description` | `str` | 否 | "" | — |
| `classes` | `list[str]` | 是 | — | — |
| `startDate` | `datetime` | 是 | — | — |
| `endDate` | `datetime` | 是 | — | — |
| `aiRule` | `dict \| None` | 否 | null | — |
| `attachments` | `list[dict]` | 否 | [] | — |
| `allowAttachments` | `bool` | 否 | false | — |

示例：

```json
{
  "title": "Python 第一章作业",
  "description": "完成练习 1~5",
  "classes": [
    "1"
  ],
  "startDate": "2026-08-25T09:00:00+08:00",
  "endDate": "2026-09-01T23:59:59+08:00",
  "aiRule": {
    "id": "1",
    "name": "默认规则",
    "maxScore": 100
  },
  "attachments": [],
  "allowAttachments": true
}
```

### 4.14 `AssignmentUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str \| None` | 否 | null | — |
| `description` | `str \| None` | 否 | null | — |
| `classes` | `list[str] \| None` | 否 | null | — |
| `startDate` | `datetime \| None` | 否 | null | — |
| `endDate` | `datetime \| None` | 否 | null | — |
| `aiRule` | `dict \| None` | 否 | null | — |
| `attachments` | `list[dict] \| None` | 否 | null | — |
| `allowAttachments` | `bool \| None` | 否 | null | — |

示例：

```json
{
  "title": "Python 第一章作业（修改）",
  "description": "完成练习 1~6",
  "classes": [
    "1"
  ],
  "endDate": "2026-09-03T23:59:59+08:00",
  "allowAttachments": true
}
```

### 4.15 `UpdateStatusRequest`

> 文档约定 status 为 draft/published/terminated；当前 Schema 未使用 Literal，负向测试可发现越界值会被接受。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `status` | `str` | 是 | — | — |
| `terminatedReason` | `str \| None` | 否 | null | — |

示例：

```json
{
  "status": "active"
}
```

### 4.16 `AiSuggestionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `plagiarismInfo` | `dict` | 是 | — | — |
| `matchSubmissionId` | `int` | 否 | null | — |

示例：

```json
{
  "plagiarismInfo": {
    "rate": 85,
    "status": "疑似"
  }
}
```

### 4.17 `SubmitRequest`

> 非草稿提交要求作业已发布、未截止、学生属于指定班级；有附件时作业必须允许附件。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `assignmentId` | `int` | 是 | — | — |
| `classId` | `int` | 是 | — | — |
| `content` | `str` | 否 | "" | — |
| `attachments` | `list[dict]` | 否 | [] | — |
| `isDraft` | `bool` | 否 | false | — |

示例：

```json
{
  "assignmentId": 1,
  "classId": 1,
  "content": "这是作业正文",
  "attachments": [],
  "isDraft": false
}
```

### 4.18 `DeleteSubmissionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `submissionId` | `int` | 是 | — | — |

示例：

```json
{
  "submissionId": 1
}
```

### 4.19 `TeacherReviewRequest`

> 当前后端未给 teacherScore 设置上下界，测试时按作业规则满分传值。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `submissionId` | `int` | 是 | — | — |
| `teacherReviewContent` | `str` | 是 | — | — |
| `teacherScore` | `float` | 是 | — | — |

示例：

```json
{
  "submissionId": 1,
  "teacherReviewContent": "完成较好",
  "teacherScore": 90
}
```

### 4.20 `MenuCreate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | — | — |
| `code` | `str` | 是 | — | — |
| `path` | `str` | 是 | — | — |
| `component` | `str \| None` | 否 | null | — |
| `redirect` | `str \| None` | 否 | null | — |
| `type` | `str` | 是 | — | — |
| `parentId` | `int \| None` | 否 | null | — |
| `icon` | `str \| None` | 否 | null | — |
| `sort` | `int` | 否 | 0 | — |
| `hidden` | `bool` | 否 | false | — |
| `status` | `str` | 否 | "active" | — |
| `meta` | `dict \| None` | 否 | null | — |
| `isSystem` | `bool` | 否 | false | — |

示例：

```json
{
  "name": "用户管理",
  "code": "system:users",
  "path": "/system/users",
  "component": "system/users/index",
  "type": "menu",
  "parentId": null,
  "icon": "User",
  "sort": 1,
  "hidden": false,
  "status": "active",
  "meta": {
    "title": "用户管理"
  },
  "isSystem": false
}
```

### 4.21 `MenuUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |
| `path` | `str \| None` | 否 | null | — |
| `component` | `str \| None` | 否 | null | — |
| `redirect` | `str \| None` | 否 | null | — |
| `type` | `str \| None` | 否 | null | — |
| `parentId` | `int \| None` | 否 | null | — |
| `icon` | `str \| None` | 否 | null | — |
| `sort` | `int \| None` | 否 | null | — |
| `hidden` | `bool \| None` | 否 | null | — |
| `status` | `str \| None` | 否 | null | — |
| `meta` | `dict \| None` | 否 | null | — |

示例：

```json
{
  "name": "用户列表",
  "path": "/system/users",
  "component": "system/users/index",
  "hidden": false,
  "status": "active"
}
```

### 4.22 `RoleCreate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | — | — |
| `code` | `str` | 是 | — | — |
| `description` | `str` | 否 | "" | — |
| `menuIds` | `list[str]` | 否 | [] | — |
| `permissions` | `list[str]` | 否 | [] | — |
| `isSystem` | `bool` | 否 | false | — |
| `status` | `str` | 否 | "active" | — |

示例：

```json
{
  "name": "测试角色",
  "code": "tester",
  "description": "接口测试角色",
  "menuIds": [
    "1",
    "2"
  ],
  "permissions": [
    "user:list"
  ],
  "isSystem": false,
  "status": "active"
}
```

### 4.23 `RoleUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |
| `description` | `str \| None` | 否 | null | — |
| `menuIds` | `list[str] \| None` | 否 | null | — |
| `permissions` | `list[str] \| None` | 否 | null | — |
| `status` | `str \| None` | 否 | null | — |

示例：

```json
{
  "name": "测试角色-修改",
  "description": "修改后的角色说明",
  "menuIds": [
    "1",
    "2"
  ],
  "permissions": [
    "user:list"
  ],
  "status": "active"
}
```

### 4.24 `AiModelUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |
| `provider` | `str \| None` | 否 | null | — |
| `modelName` | `str \| None` | 否 | null | — |
| `baseUrl` | `str \| None` | 否 | null | — |
| `apiKey` | `str \| None` | 否 | null | — |
| `accessKey` | `str \| None` | 否 | null | — |
| `secretKey` | `str \| None` | 否 | null | — |
| `status` | `str \| None` | 否 | null | — |
| `isDefault` | `bool \| None` | 否 | null | — |

示例：

```json
{
  "name": "DeepSeek Chat",
  "provider": "deepseek",
  "modelName": "deepseek-chat",
  "baseUrl": "https://api.deepseek.com/v1",
  "apiKey": "sk-test",
  "status": "active",
  "isDefault": true
}
```

### 4.25 `AiRuleCreate`

> createdBy 由服务端覆盖，客户端不要传；visibility 只能是 private/public/system。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | — | — |
| `description` | `str` | 否 | "" | — |
| `modelType` | `str` | 是 | — | — |
| `prompt` | `str` | 是 | — | — |
| `status` | `str` | 否 | "active" | — |
| `visibility` | `AiRuleVisibility` | 否 | "private" | 可选值 private / public / system |
| `tags` | `list[str]` | 否 | [] | — |
| `maxScore` | `int` | 否 | 100 | — |
| `criteria` | `list[AiRuleCriterion] \| None` | 否 | null | — |
| `createdBy` | `dict \| None` | 否 | null | — |

示例：

```json
{
  "name": "Python 作业规则",
  "description": "测试规则",
  "modelType": "deepseek",
  "prompt": "请按评分项批改",
  "status": "active",
  "visibility": "private",
  "tags": [
    "Python"
  ],
  "maxScore": 100,
  "criteria": [
    {
      "id": "c1",
      "title": "正确性",
      "maxScore": 60,
      "instructions": "结果正确"
    }
  ]
}
```

### 4.26 `AiRuleUpdate`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |
| `description` | `str \| None` | 否 | null | — |
| `modelType` | `str \| None` | 否 | null | — |
| `prompt` | `str \| None` | 否 | null | — |
| `status` | `str \| None` | 否 | null | — |
| `visibility` | `AiRuleVisibility \| None` | 否 | null | 可选值 private / public / system |
| `tags` | `list[str] \| None` | 否 | null | — |
| `maxScore` | `int \| None` | 否 | null | — |
| `criteria` | `list[AiRuleCriterion] \| None` | 否 | null | — |

示例：

```json
{
  "name": "Python 作业规则（修改）",
  "prompt": "请按照最新评分项批改",
  "status": "active",
  "visibility": "private",
  "maxScore": 100
}
```

### 4.27 `CopyRuleRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | null | — |

示例：

```json
{
  "name": "Python 作业规则-副本"
}
```

### 4.28 `CreateRunRequest`

> JSON 字段必须用 pageContext（camelCase）；session_id 为 8~64 位字母/数字/下划线/连字符。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `message` | `str` | 是 | — | 最短1；最长4000 |
| `session_id` | `str` | 是 | — | — |
| `pageContext` | `str \| None` | 否 | null | 最长200 |

示例：

```json
{
  "message": "帮我分析这次作业",
  "session_id": "session_20260825",
  "pageContext": "/teacher/assignments"
}
```

### 4.29 `SubmitFeedbackRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `rating` | `Literal[1, -1]` | 是 | — | 可选值 1 / -1 |
| `comment` | `str \| None` | 否 | null | 最长500 |

示例：

```json
{
  "rating": 1
}
```

### 4.30 `ContentAccessRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `reason` | `str` | 是 | — | 最长500 |

示例：

```json
{
  "reason": "课程负责人授权审计"
}
```

### 4.31 `CreateSessionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 否 | "新会话" | 最长255 |

示例：

```json
{
  "title": "Python 第一章作业"
}
```

### 4.32 `RenameSessionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 是 | — | 最长255 |

示例：

```json
{
  "title": "Python 第一章作业"
}
```

### 4.33 `CreateActionDraftRequest`

> riskLevel 与 idempotencySeed 虽在请求模型中，但后端会按动作重新计算/覆盖，不应依赖客户端值。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `actionType` | `str` | 是 | — | — |
| `targetType` | `str` | 是 | — | 最短1；最长64 |
| `targetId` | `str \| None` | 否 | null | — |
| `parameters` | `dict` | 是 | — | — |
| `summary` | `str` | 是 | — | 最短1；最长1000 |
| `riskLevel` | `str` | 是 | — | — |
| `runId` | `str \| None` | 否 | null | — |
| `ttlSeconds` | `int` | 否 | 900 | >=1；<=3600 |
| `idempotencySeed` | `str` | 否 | "" | 最长128 |

示例：

```json
{
  "actionType": "create_assignment_draft",
  "targetType": "assignment",
  "targetId": null,
  "parameters": {
    "title": "作业草稿"
  },
  "summary": "创建作业草稿",
  "riskLevel": "medium",
  "runId": null,
  "ttlSeconds": 900,
  "idempotencySeed": ""
}
```

### 4.34 `ApproveActionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `payload` | `dict` | 是 | — | — |

示例：

```json
{
  "payload": {
    "confirmed": true
  }
}
```

### 4.35 `RejectActionRequest`

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `reason` | `str` | 是 | — | 最短1；最长1000 |

示例：

```json
{
  "reason": "课程负责人授权审计"
}
```

### 4.36 `ChatRequest`

> session_id 为 8~64 位字母/数字/下划线/连字符。

| JSON 字段 | 类型 | 是否必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `message` | `str` | 是 | — | — |
| `session_id` | `str` | 是 | — | — |

示例：

```json
{
  "message": "帮我分析这次作业",
  "session_id": "session_20260825"
}
```

### 4.X 常用嵌套对象

`criteria` 数组元素：

| 字段 | 类型 | 必填 | 默认/说明 |
|---|---|---|---|
| `id` | string | 否 | null |
| `title` | string | 是 | 评分维度名称 |
| `maxScore` | number | 是 | 该维度满分 |
| `instructions` | string | 否 | 默认空字符串 |

`attachments` 数组元素（前端提交给后端）：

| 字段 | 类型 | 来源 |
|---|---|---|
| `fileName` | string | 上传前原文件名 |
| `fileUrl` | string | 上传接口返回，如 `/uploads/xxx.docx` |
| `fileSize` | int | 上传接口返回的字节数 |
| `fileType` | string | MIME 类型 |

`aiRule` 常用结构为 `{id,name,maxScore,...}`；后端作业 Schema 将它作为 dict 接收，不会再次逐字段校验。

### 4.Y 批量导入用户（无 Pydantic 模型）

`POST /api/users/batch-import` 的请求体是**裸数组**，不是 `{users:[...]}`。后端当前实际读取 `username`、`email`、`studentId`、`name`、`role`；Excel 解析还会产生 `phone`，但当前 CRUD 没有保存 phone。

```json
[
  {
    "username": "student003",
    "name": "批量学生1",
    "email": "student003@example.com",
    "studentId": "20260003",
    "role": "student"
  }
]
```

---

## 5. 112 项接口详细说明

本节采用“一个接口一个小节”的纵向版式，不再把 Path、Query 和请求体挤在一张超宽表中。JSON 请求体均提供可复制的 `{}` 或 `[]` 示例；Query 示例虽然也写成对象，但实际应通过 URL 查询串或 requests 的 `params` 发送。

普通成功响应仍使用第 2.3 节的 `{code,data,message}` 外层；每个接口末尾只说明其中 `data` 的内容，文件流和 SSE 除外。

### 5.1 认证（6 条）

#### AUTH-01 · `POST /api/v1/auth/login`

| 项目 | 内容 |
|---|---|
| 用途 | 用户登录 — 支持用户名/邮箱/学号登录，返回 JWT + RefreshToken |
| 权限 | 公开 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 否 | — | 公开接口，不需要 Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> 账号字段可填用户名、邮箱或学号。

```json
{
  "usernameOrEmailOrStudentId": "student001",
  "password": "Test@123456"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `usernameOrEmailOrStudentId` | `str` | 是 | `—` | — |
| `password` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：token、refreshToken、expiresIn、userId、mustChangePassword、isFirstLogin、user。

---

#### AUTH-02 · `POST /api/v1/auth/logout`

| 项目 | 内容 |
|---|---|
| 用途 | 退出登录 — 撤销当前用户所有 RefreshToken |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success}。

---

#### AUTH-03 · `POST /api/v1/auth/refresh-token`

| 项目 | 内容 |
|---|---|
| 用途 | 刷新令牌 — 用 RefreshToken 换取新的 JWT + RefreshToken |
| 权限 | 公开 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 否 | — | 公开接口，不需要 Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "refreshToken": "{{refresh_token}}"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `refreshToken` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：token、refreshToken、expiresIn。

---

#### AUTH-04 · `GET /api/v1/auth/profile`

| 项目 | 内容 |
|---|---|
| 用途 | 获取当前登录用户信息 |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：当前 user 对象。

---

#### AUTH-05 · `PUT /api/v1/auth/password`

| 项目 | 内容 |
|---|---|
| 用途 | 修改密码 — 需校验原密码与新密码一致性 |
| 权限 | 登录 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> newPassword 必须与 confirmPassword 相同；当前后端 Schema 没有限制最短长度。

```json
{
  "currentPassword": "Old@123456",
  "newPassword": "New@123456",
  "confirmPassword": "New@123456"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `currentPassword` | `str` | 是 | `—` | — |
| `newPassword` | `str` | 是 | `—` | — |
| `confirmPassword` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：{message}。

---

#### AUTH-06 · `PUT /api/v1/auth/first-password-change`

| 项目 | 内容 |
|---|---|
| 用途 | 首次登录强制改密 — 改密后取消 mustChangePassword 标记 |
| 权限 | 登录 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> newPassword 必须与 confirmPassword 相同；当前后端 Schema 没有限制最短长度。

```json
{
  "currentPassword": "Old@123456",
  "newPassword": "New@123456",
  "confirmPassword": "New@123456"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `currentPassword` | `str` | 是 | `—` | — |
| `newPassword` | `str` | 是 | `—` | — |
| `confirmPassword` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：{message}，并清除 mustChangePassword。

---

### 5.2 用户管理（8 条）

#### USER-01 · `GET /api/users`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询用户列表 — 仅超级管理员；支持角色过滤、关键字搜索、字段排序 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `10` | — |
| `role` | `string` | 否 | `—` | 可选值：student / teacher / superadmin |
| `status` | `string` | 否 | `—` | 可选值：active / inactive / locked |
| `keyword` | `string` | 否 | `—` | 匹配姓名、用户名、邮箱、学号 |
| `sortField` | `string` | 否 | `"createdAt"` | — |
| `sortOrder` | `string` | 否 | `"desc"` | 可选值：asc / desc |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "role": "student",
  "status": "active",
  "keyword": "student",
  "sortField": "createdAt",
  "sortOrder": "desc"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,limit}；items 不含 password。

---

#### USER-02 · `GET /api/users/{user_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 根据 ID 查询用户信息（不含密码等敏感字段） |
| 权限 | 登录 |
| Content-Type | 无请求体 |

> **注意：** 当前仅要求登录，并非仅超管或本人。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `user_id` | `int` | 是 | `2` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：用户对象；不含 password。

---

#### USER-03 · `POST /api/users`

| 项目 | 内容 |
|---|---|
| 用途 | 创建用户（仅超级管理员）— 服务端校验字段与唯一性 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> role=student 时 studentId 为业务必填，后端已校验；非学生角色会清空 studentId。email 必须匹配 `^[^\s@]+@[^\s@]+\.[^\s@]+$`，phone（非空时）必须匹配 `^1[3-9]\d{9}$`；username、email、studentId 均需唯一。

```json
{
  "username": "student002",
  "email": "student002@example.com",
  "password": "Test@123456",
  "name": "测试学生2",
  "role": "student",
  "studentId": "20260002",
  "phone": "13800000002",
  "status": "active",
  "mustChangePassword": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `username` | `str` | 是 | `—` | 最短2；最长20 |
| `email` | `str` | 是 | `—` | 最长128 |
| `password` | `str` | 是 | `—` | 最短6 |
| `name` | `str` | 是 | `—` | 最短1；最长64 |
| `role` | `UserRole` | 否 | `"student"` | 可选值 student / teacher / superadmin |
| `studentId` | `str \| None` | 否 | `null` | 最长64 |
| `phone` | `str \| None` | 否 | `null` | 最长32 |
| `status` | `UserStatus` | 否 | `"active"` | 可选值 active / inactive / locked |
| `mustChangePassword` | `bool` | 否 | `false` | — |

##### 成功响应

`data` 内容：创建后的用户对象；不含 password。

---

#### USER-04 · `PATCH /api/users/{user_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 更新用户信息（仅超级管理员）— 单角色设计，role 直接随本接口修改 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `user_id` | `int` | 是 | `2` |

##### Query 参数

无。

##### JSON 请求体

> 全部字段可选；改为 student 时最终必须有 studentId；改为非 student 时后端清空学号。email 必须匹配 `^[^\s@]+@[^\s@]+\.[^\s@]+$`，phone（非空时）必须匹配 `^1[3-9]\d{9}$`；username、email、studentId 均需唯一。

```json
{
  "name": "修改后的姓名",
  "email": "student002_new@example.com",
  "role": "student",
  "studentId": "20260002",
  "phone": "13900000002",
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | 最短1；最长64 |
| `email` | `str \| None` | 否 | `null` | 最长128 |
| `role` | `UserRole \| None` | 否 | `null` | 可选值 student / teacher / superadmin |
| `status` | `UserStatus \| None` | 否 | `null` | 可选值 active / inactive / locked |
| `studentId` | `str \| None` | 否 | `null` | 最长64 |
| `phone` | `str \| None` | 否 | `null` | 最长32 |
| `avatar` | `str \| None` | 否 | `null` | 最长512 |
| `password` | `str \| None` | 否 | `null` | 最短6 |

##### 成功响应

`data` 内容：更新后的用户对象；不含 password。

---

#### USER-05 · `DELETE /api/users/{user_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 删除用户（仅超级管理员） |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `user_id` | `int` | 是 | `2` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success,message}。

---

#### USER-06 · `POST /api/users/{user_id}/reset-password`

| 项目 | 内容 |
|---|---|
| 用途 | 管理员重置用户密码（仅超级管理员）— 重置后强制改密 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `user_id` | `int` | 是 | `2` |

##### Query 参数

无。

##### JSON 请求体

> 不传 newPassword 时使用 DEFAULT_PASSWORD（默认 123456789），重置后 mustChangePassword=true。

```json
{
  "newPassword": "New@123456"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `newPassword` | `str \| None` | 否 | `null` | 最短6 |

##### 成功响应

`data` 内容：{success,message}；message 当前会包含新密码。

---

#### USER-07 · `POST /api/users/batch-import`

| 项目 | 内容 |
|---|---|
| 用途 | 批量导入用户（管理员/教师）— 逐条校验唯一性 |
| 权限 | 超级管理员/教师 |
| Content-Type | `application/json` |

> **注意：** 教师也可调用；当前后端未限制数组项 role，详见文末风险清单。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

请求体必须是**裸数组**，不是 `{"users": [...]}`：

```json
[
  {
    "username": "student003",
    "name": "批量学生1",
    "email": "student003@example.com",
    "studentId": "20260003",
    "role": "student"
  }
]
```

| 数组元素字段 | 类型 | 必填/默认 | 说明 |
|---|---|---|---|
| `name` | string | 必填 | 用户姓名 |
| `studentId` | string | 学生建议必填 | 学号 |
| `username` | string | 可选 | 缺省时由后端推导 |
| `email` | string | 可选 | 缺省时由后端推导 |
| `role` | string | 默认 `student` | 当前存在权限风险，见第 10 节 |
| `phone` | string | 可选 | 当前不会写入数据库 |

##### 成功响应

`data` 内容：{success,total,successCount,failureCount,failures[]}。

---

#### USER-08 · `POST /api/users/batch-delete`

| 项目 | 内容 |
|---|---|
| 用途 | 批量删除用户（仅超级管理员）— 超管不可删 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "userIds": []
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `userIds` | `list[str]` | 是 | `—` | — |

##### 成功响应

`data` 内容：{success,total,successCount,failureCount,failures[]}。

---

### 5.3 班级（11 条）

#### CLASS-01 · `GET /api/classes/list`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询班级列表 — 支持状态/教师过滤、名称/邀请码搜索，自动按角色做数据隔离 |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `10` | — |
| `status` | `string` | 否 | `—` | 可选值：active / inactive / disbanded |
| `search` | `string` | 否 | `—` | 匹配班级名或邀请码 |
| `teacherId` | `int` | 否 | `—` | — |
| `sortField` | `string` | 否 | `"createdAt"` | — |
| `sortOrder` | `string` | 否 | `"desc"` | 可选值：asc / desc |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "status": "active",
  "search": "Python",
  "teacherId": 2,
  "sortField": "createdAt",
  "sortOrder": "desc"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,limit}；按当前角色隔离数据。

---

#### CLASS-02 · `GET /api/classes/{class_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 获取班级详情 — 含教师姓名；仅班级归属教师、超级管理员或在班学生可访问 |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：班级对象 + teacherName。

---

#### CLASS-03 · `POST /api/classes/create`

| 项目 | 内容 |
|---|---|
| 用途 | 创建班级 — 管理员可指定 teacherId 代教师创建，教师则自动使用自身ID |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "测试学生",
  "description": "接口测试数据",
  "maxStudents": 50
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | `—` | — |
| `description` | `str` | 否 | `""` | — |
| `code` | `str \| None` | 否 | `null` | — |
| `maxStudents` | `int` | 否 | `200` | — |
| `teacherId` | `int \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：{message,classId}。

---

#### CLASS-04 · `POST /api/classes/{class_id}/edit`

| 项目 | 内容 |
|---|---|
| 用途 | 更新班级信息 — 教师本人或管理员可操作，管理员可更换授课教师 |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "软件测试2班",
  "description": "更新班级说明",
  "maxStudents": 60,
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |
| `description` | `str \| None` | 否 | `null` | — |
| `maxStudents` | `int \| None` | 否 | `null` | — |
| `teacherId` | `int \| None` | 否 | `null` | — |
| `status` | `str \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：{message}。

---

#### CLASS-05 · `POST /api/classes/{class_id}/close`

| 项目 | 内容 |
|---|---|
| 用途 | 解散班级 — 状态置 disbanded，学生状态置 left（教师本人或管理员） |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message}。

---

#### CLASS-06 · `POST /api/classes/{class_id}/regenerate-code`

| 项目 | 内容 |
|---|---|
| 用途 | 重新生成班级邀请码（教师本人或管理员） |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message,inviteCode}。

---

#### CLASS-07 · `GET /api/classes/{class_id}/students`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询班级学生列表 — 支持状态过滤、姓名/学号搜索；仅班级归属教师、超级管理员或在班学生可访问 |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `20` | — |
| `status` | `string` | 否 | `—` | 可选值：active / inactive / left |
| `search` | `string` | 否 | `—` | 匹配学生姓名或学号 |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "status": "active",
  "search": "Python"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,limit}。

---

#### CLASS-08 · `POST /api/classes/{class_id}/students`

| 项目 | 内容 |
|---|---|
| 用途 | 教师批量添加学生到班级 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "studentIds": [
    "3",
    "4"
  ]
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `studentIds` | `list[str]` | 是 | `—` | — |

##### 成功响应

`data` 内容：{success:[id],failed:[{id,reason}]} 。

---

#### CLASS-09 · `POST /api/classes/join`

| 项目 | 内容 |
|---|---|
| 用途 | 学生通过邀请码加入班级 |
| 权限 | 学生 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "code": "ABC123"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `code` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：{message,classId}。

---

#### CLASS-10 · `POST /api/classes/{class_id}/students/status`

| 项目 | 内容 |
|---|---|
| 用途 | 教师批量更新班级学生状态 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "studentIds": [
    "3",
    "4"
  ],
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `studentIds` | `list[str]` | 是 | `—` | — |
| `status` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：批量处理结果。

---

#### CLASS-11 · `POST /api/classes/{class_id}/leave`

| 项目 | 内容 |
|---|---|
| 用途 | 学生退出班级 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `class_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message}。

---

### 5.4 作业（13 条）

#### ASSIGN-01 · `GET /api/teacher/assignments`

| 项目 | 内容 |
|---|---|
| 用途 | 教师端分页查询自己的作业列表 — 含提交/批改统计 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `pageSize` | `int` | 否 | `10` | — |
| `status` | `string` | 否 | `—` | 可选值：draft / published / terminated |
| `title` | `string` | 否 | `—` | 标题模糊搜索 |
| `className` | `string` | 否 | `—` | 班级名模糊搜索 |
| `isExpired` | `bool` | 否 | `—` | 可选值：true / false |
| `startDate` | `ISO 8601` | 否 | `—` | — |
| `endDate` | `ISO 8601` | 否 | `—` | — |
| `sortBy` | `string` | 否 | `"createdAt"` | — |
| `sortOrder` | `string` | 否 | `"desc"` | 可选值：asc / desc |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "pageSize": 10,
  "status": "active",
  "title": "Python 作业",
  "className": "软件测试班",
  "isExpired": false,
  "startDate": "2026-08-25T00:00:00+08:00",
  "endDate": "2026-09-01T23:59:59+08:00",
  "sortBy": "createdAt",
  "sortOrder": "desc"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,pageSize}；含提交/批改统计。

---

#### ASSIGN-02 · `GET /api/teacher/assignments/{assignment_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 获取单个作业详情 — 含提交统计；仅限作业归属教师 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：作业对象 + submissionStats + totalStudents。

---

#### ASSIGN-03 · `GET /api/teacher/assignments/{assignment_id}/students`

| 项目 | 内容 |
|---|---|
| 用途 | 查询某作业下的学生提交列表 — 含学生姓名/得分；仅限作业归属教师 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `20` | — |
| `classId` | `int` | 否 | `—` | — |
| `studentName` | `string` | 否 | `—` | — |
| `studentNumber` | `string` | 否 | `—` | — |
| `submissionStatus` | `string` | 否 | `—` | 可选值：draft / submitted / ai_reviewed / teacher_reviewed |
| `gradingStatus` | `string` | 否 | `—` | 可选值：pending / ai_reviewed / teacher_reviewed |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "classId": 1,
  "studentName": "测试学生",
  "studentNumber": "20260002",
  "submissionStatus": "submitted",
  "gradingStatus": "pending"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,limit,assignment}。

---

#### ASSIGN-04 · `POST /api/teacher/assignments`

| 项目 | 内容 |
|---|---|
| 用途 | 创建作业 — 关联班级，状态默认 draft |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> classes 是班级 ID 字符串数组；日期为 ISO 8601。当前未校验起止时间先后和班级归属。

```json
{
  "title": "Python 第一章作业",
  "description": "完成练习 1~5",
  "classes": [
    "1"
  ],
  "startDate": "2026-08-25T09:00:00+08:00",
  "endDate": "2026-09-01T23:59:59+08:00",
  "aiRule": {
    "id": "1",
    "name": "默认规则",
    "maxScore": 100
  },
  "attachments": [],
  "allowAttachments": true
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 是 | `—` | — |
| `description` | `str` | 否 | `""` | — |
| `classes` | `list[str]` | 是 | `—` | — |
| `startDate` | `datetime` | 是 | `—` | — |
| `endDate` | `datetime` | 是 | `—` | — |
| `aiRule` | `dict \| None` | 否 | `null` | — |
| `attachments` | `list[dict]` | 否 | `[]` | — |
| `allowAttachments` | `bool` | 否 | `false` | — |

##### 成功响应

`data` 内容：创建后的作业对象（status=draft）。

---

#### ASSIGN-05 · `POST /api/teacher/assignments/{assignment_id}/update`

| 项目 | 内容 |
|---|---|
| 用途 | 更新作业 — 仅作业创建教师可操作 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "title": "Python 第一章作业（修改）",
  "description": "完成练习 1~6",
  "classes": [
    "1"
  ],
  "endDate": "2026-09-03T23:59:59+08:00",
  "allowAttachments": true
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str \| None` | 否 | `null` | — |
| `description` | `str \| None` | 否 | `null` | — |
| `classes` | `list[str] \| None` | 否 | `null` | — |
| `startDate` | `datetime \| None` | 否 | `null` | — |
| `endDate` | `datetime \| None` | 否 | `null` | — |
| `aiRule` | `dict \| None` | 否 | `null` | — |
| `attachments` | `list[dict] \| None` | 否 | `null` | — |
| `allowAttachments` | `bool \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：更新后的作业对象。

---

#### ASSIGN-06 · `POST /api/teacher/assignments/{assignment_id}/status`

| 项目 | 内容 |
|---|---|
| 用途 | 更新作业状态(draft/published/terminated) |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

> 文档约定 status 为 draft/published/terminated；当前 Schema 未使用 Literal，负向测试可发现越界值会被接受。

```json
{
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `status` | `str` | 是 | `—` | — |
| `terminatedReason` | `str \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：更新后的作业对象。

---

#### ASSIGN-07 · `POST /api/teacher/assignments/{assignment_id}/delete`

| 项目 | 内容 |
|---|---|
| 用途 | 删除作业 — 同时删除关联的提交记录 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

> **注意：** 实际实现为作业软删除并保留提交记录；路由注释中的“同时删除提交”已经过时。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message}；后端软删除。

---

#### ASSIGN-08 · `POST /api/teacher/assignments/{assignment_id}/plagiarism`

| 项目 | 内容 |
|---|---|
| 用途 | 作业查重 — 对该作业所有学生提交进行两两比对，返回重复率排名 |
| 权限 | 教师 |
| Content-Type | `multipart/form-data` |

> **注意：** 无模板/自定义参数时可发送空请求；有任一参数时使用 multipart/form-data。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是，由客户端自动生成 | `multipart/form-data; boundary=...` | requests 使用 `files=`/`data=` 时不要手动设置，否则可能丢失 boundary |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### Form / File 参数

| 参数 | 位置 | 类型 | 必填 | 示例 |
|---|---|---|---|---|
| `passRate` | Form | `int \| None` | 否 | `80` |
| `phraseWeight` | Form | `float \| None` | 否 | `0.6` |
| `topicWeight` | Form | `float \| None` | 否 | `0.4` |
| `template_file` | File | `UploadFile \| None` | 否 | `@template.docx` |

`multipart/form-data` 示例：

```text
passRate=80
phraseWeight=0.6
topicWeight=0.4
template_file=@template.docx
```

##### 成功响应

`data` 内容：{results,skipped,total,suspectCount,passRate,...}。

---

#### ASSIGN-09 · `GET /api/teacher/submissions/compare`

| 项目 | 内容 |
|---|---|
| 用途 | 对比预览 — 返回两份提交的全文和命中片段，用于前端左右并排展示，命中部分标黄 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `submission_id` | `int` | 是 | `—` | — |
| `match_submission_id` | `int` | 是 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "submission_id": 1,
  "match_submission_id": 2
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{studentA,studentB,fileA,fileB,pdfUrlA,pdfUrlB,contentHtmlA,contentHtmlB,snippets}。

---

#### ASSIGN-10 · `POST /api/teacher/submissions/{submission_id}/ai-suggestion`

| 项目 | 内容 |
|---|---|
| 用途 | AI 建议 — 结合查重结果和大模型，针对学生作业提出分析和建议。 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `submission_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "plagiarismInfo": {
    "rate": 85,
    "status": "疑似"
  }
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `plagiarismInfo` | `dict` | 是 | `—` | — |
| `matchSubmissionId` | `int` | 否 | `null` | — |

##### 成功响应

`data` 内容：{suggestion}。

---

#### ASSIGN-11 · `GET /api/student/assignments`

| 项目 | 内容 |
|---|---|
| 用途 | 学生查询已发布的作业列表 — 含每个作业的提交状态 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `classId` | `int` | 否 | `—` | — |
| `businessStatus` | `string` | 否 | `—` | 可选值：all / todo / draft / completed / reviewed / expired |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "classId": 1,
  "businessStatus": "todo"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total}；每项含 submissionStatus、businessStatus、isExpired。

---

#### ASSIGN-12 · `GET /api/student/assignments/statistics`

| 项目 | 内容 |
|---|---|
| 用途 | 学生作业统计 — 总数/已提交/已批改/待办/草稿/过期 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `classId` | `int` | 否 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "classId": 1
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{totalAssignments,submittedCount,reviewedCount,pendingCount,todoCount,draftCount,expiredCount}。

---

#### ASSIGN-13 · `GET /api/student/assignments/{assignment_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 学生查看作业详情 — 含自己的提交记录 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：作业详情 + 当前学生 submission + isExpired。

---

### 5.5 提交（4 条）

#### SUBMIT-01 · `POST /api/students/submissions/submit`

| 项目 | 内容 |
|---|---|
| 用途 | 学生提交作业 — 非草稿提交后投递持久化 AI 批改任务。 |
| 权限 | 学生 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> 非草稿提交要求作业已发布、未截止、学生属于指定班级；有附件时作业必须允许附件。

```json
{
  "assignmentId": 1,
  "classId": 1,
  "content": "这是作业正文",
  "attachments": [],
  "isDraft": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `assignmentId` | `int` | 是 | `—` | — |
| `classId` | `int` | 是 | `—` | — |
| `content` | `str` | 否 | `""` | — |
| `attachments` | `list[dict]` | 否 | `[]` | — |
| `isDraft` | `bool` | 否 | `false` | — |

##### 成功响应

`data` 内容：{id,assignmentId,studentId,status,submittedAt,updatedAt,isDraft,submissionCount,gradingRunId,gradingSchedulingStatus}。

---

#### SUBMIT-02 · `GET /api/students/submissions/my/{assignment_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 学生查看自己的提交详情 — 含 AI批改/教师批改结果 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `assignment_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{assignment,submission,aiReview,teacherReview}。

---

#### SUBMIT-03 · `POST /api/students/submissions/delete`

| 项目 | 内容 |
|---|---|
| 用途 | 学生删除自己的草稿提交 — 只能删除 draft 状态 |
| 权限 | 学生 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "submissionId": 1
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `submissionId` | `int` | 是 | `—` | — |

##### 成功响应

`data` 内容：{success,message,resourceId}。

---

#### SUBMIT-04 · `POST /api/teacher/submissions/delete`

| 项目 | 内容 |
|---|---|
| 用途 | 教师删除学生提交 — 让学生可重新提交 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "submissionId": 1
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `submissionId` | `int` | 是 | `—` | — |

##### 成功响应

`data` 内容：{success,message,resourceId}。

---

### 5.6 教师批改（3 条）

#### REVIEW-01 · `GET /api/teachers/submissions/list`

| 项目 | 内容 |
|---|---|
| 用途 | 教师端分页查询提交列表 — 仅返回当前教师自己作业的提交，支持按作业/班级/状态过滤 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `20` | — |
| `assignmentId` | `int` | 否 | `—` | — |
| `classId` | `int` | 否 | `—` | — |
| `status` | `string` | 否 | `—` | 可选值：draft / submitted / ai_reviewed / teacher_reviewed |
| `studentName` | `string` | 否 | `—` | — |
| `studentNumber` | `string` | 否 | `—` | — |
| `sortBy` | `string` | 否 | `"submittedAt"` | — |
| `sortOrder` | `string` | 否 | `"desc"` | 可选值：asc / desc |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "assignmentId": 1,
  "classId": 1,
  "status": "active",
  "studentName": "测试学生",
  "studentNumber": "20260002",
  "sortBy": "createdAt",
  "sortOrder": "desc"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,pageSize}。

---

#### REVIEW-02 · `GET /api/teachers/submissions/detail/{submission_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 获取单个提交详情 — 含学生信息、附件列表；仅限作业归属教师 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `submission_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：提交详情 + 学生/作业/附件/评分信息。

---

#### REVIEW-03 · `POST /api/teachers/submissions/review`

| 项目 | 内容 |
|---|---|
| 用途 | 教师提交批改 — 写入得分和评语，状态置 teacher_reviewed；仅限作业归属教师 |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> 当前后端未给 teacherScore 设置上下界，测试时按作业规则满分传值。

```json
{
  "submissionId": 1,
  "teacherReviewContent": "完成较好",
  "teacherScore": 90
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `submissionId` | `int` | 是 | `—` | — |
| `teacherReviewContent` | `str` | 是 | `—` | — |
| `teacherScore` | `float` | 是 | `—` | — |

##### 成功响应

`data` 内容：更新后的教师批改结果。

---

### 5.7 看板（7 条）

#### DASH-01 · `GET /api/admin/dashboard/overview`

| 项目 | 内容 |
|---|---|
| 用途 | 管理员看板概览 — 用户/班级/作业/提交总数 + 分布统计 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：用户/班级/作业/提交总数与分布。

---

#### DASH-02 · `GET /api/admin/dashboard/ai-models`

| 项目 | 内容 |
|---|---|
| 用途 | AI 模型使用统计 — 各模型在线状态/余额/用量 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：模型在线状态、余额、用量统计。

---

#### DASH-03 · `GET /api/admin/dashboard/recent-users`

| 项目 | 内容 |
|---|---|
| 用途 | 获取最近新增的用户列表 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `limit` | `int` | 否 | `10` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "limit": 10
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：最近新增用户数组。

---

#### DASH-04 · `GET /api/admin/dashboard/health`

| 项目 | 内容 |
|---|---|
| 用途 | 系统健康检查（运维接口）— 运行时长/时间戳 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{status,uptime,timestamp} 类健康数据。

---

#### DASH-05 · `GET /api/teacher/dashboard/stats`

| 项目 | 内容 |
|---|---|
| 用途 | 教师看板统计 — 班级/学生/作业/待批改/分数分析 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：班级、学生、作业、待批改、分数分析。

---

#### DASH-06 · `GET /api/teacher/dashboard/pending-tasks`

| 项目 | 内容 |
|---|---|
| 用途 | 教师待办 — 即将截止作业 + 待批改提交 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：即将截止作业与待批改提交。

---

#### DASH-07 · `GET /api/student/dashboard/stats`

| 项目 | 内容 |
|---|---|
| 用途 | 学生看板统计 — 已完成/平均分/班级数/按时率/成绩分布 |
| 权限 | 学生 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：完成数、平均分、班级数、按时率、成绩分布。

---

### 5.8 菜单与角色权限（11 条）

#### PERM-01 · `GET /api/permissions/user-roles/users/{user_id}/resources`

| 项目 | 内容 |
|---|---|
| 用途 | 获取用户资源 — 角色/权限/菜单树(user_id=current 表示当前用户；仅可查自己，superadmin 可查任意) |
| 权限 | 登录 |
| Content-Type | 无请求体 |

> **注意：** user_id 可传 current；普通用户只能查自己，superadmin 可查任意。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `user_id` | `str` | 是 | `2` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{roles,permissions,menus} 资源集合。

---

#### PERM-02 · `GET /api/permissions/menus`

| 项目 | 内容 |
|---|---|
| 用途 | 查询菜单列表 — tree=true 返回树形结构 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `tree` | `bool-string` | 否 | `—` | 可选值：true / false；必须传字符串；true 返回树 |
| `name` | `string` | 否 | `—` | — |
| `path` | `string` | 否 | `—` | — |
| `status` | `string` | 否 | `—` | — |
| `hidden` | `bool-string` | 否 | `—` | 可选值：true / false |
| `type` | `string` | 否 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "tree": "true",
  "name": "用户管理",
  "path": "/system/users",
  "status": "active",
  "hidden": "false",
  "type": "menu"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：菜单数组；tree=true 时为树。

---

#### PERM-03 · `GET /api/permissions/menus/{menu_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 根据 ID 查询菜单 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `menu_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：菜单对象。

---

#### PERM-04 · `POST /api/permissions/menus`

| 项目 | 内容 |
|---|---|
| 用途 | 创建菜单 — 校验 code 唯一性 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "用户管理",
  "code": "system:users",
  "path": "/system/users",
  "component": "system/users/index",
  "type": "menu",
  "parentId": null,
  "icon": "User",
  "sort": 1,
  "hidden": false,
  "status": "active",
  "meta": {
    "title": "用户管理"
  },
  "isSystem": false
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | `—` | — |
| `code` | `str` | 是 | `—` | — |
| `path` | `str` | 是 | `—` | — |
| `component` | `str \| None` | 否 | `null` | — |
| `redirect` | `str \| None` | 否 | `null` | — |
| `type` | `str` | 是 | `—` | — |
| `parentId` | `int \| None` | 否 | `null` | — |
| `icon` | `str \| None` | 否 | `null` | — |
| `sort` | `int` | 否 | `0` | — |
| `hidden` | `bool` | 否 | `false` | — |
| `status` | `str` | 否 | `"active"` | — |
| `meta` | `dict \| None` | 否 | `null` | — |
| `isSystem` | `bool` | 否 | `false` | — |

##### 成功响应

`data` 内容：创建后的菜单对象。

---

#### PERM-05 · `PUT /api/permissions/menus/{menu_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 更新菜单信息 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `menu_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "用户列表",
  "path": "/system/users",
  "component": "system/users/index",
  "hidden": false,
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |
| `path` | `str \| None` | 否 | `null` | — |
| `component` | `str \| None` | 否 | `null` | — |
| `redirect` | `str \| None` | 否 | `null` | — |
| `type` | `str \| None` | 否 | `null` | — |
| `parentId` | `int \| None` | 否 | `null` | — |
| `icon` | `str \| None` | 否 | `null` | — |
| `sort` | `int \| None` | 否 | `null` | — |
| `hidden` | `bool \| None` | 否 | `null` | — |
| `status` | `str \| None` | 否 | `null` | — |
| `meta` | `dict \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：更新后的菜单对象。

---

#### PERM-06 · `DELETE /api/permissions/menus/{menu_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 删除菜单 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `menu_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success}。

---

#### PERM-07 · `GET /api/permissions/roles`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询角色列表 — 支持搜索/状态过滤 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `limit` | `int` | 否 | `20` | — |
| `search` | `string` | 否 | `—` | 当前只匹配角色名称 |
| `status` | `string` | 否 | `—` | — |
| `isSystem` | `bool-string` | 否 | `—` | 可选值：true / false |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "limit": 10,
  "search": "Python",
  "status": "active",
  "isSystem": "false"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,limit}。

---

#### PERM-08 · `GET /api/permissions/roles/{role_id}/with-menus`

| 项目 | 内容 |
|---|---|
| 用途 | 查询角色及其关联的菜单 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `role_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：角色对象 + menus。

---

#### PERM-09 · `POST /api/permissions/roles`

| 项目 | 内容 |
|---|---|
| 用途 | 创建角色 — 校验 code 唯一性 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "测试角色",
  "code": "tester",
  "description": "接口测试角色",
  "menuIds": [
    "1",
    "2"
  ],
  "permissions": [
    "user:list"
  ],
  "isSystem": false,
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | `—` | — |
| `code` | `str` | 是 | `—` | — |
| `description` | `str` | 否 | `""` | — |
| `menuIds` | `list[str]` | 否 | `[]` | — |
| `permissions` | `list[str]` | 否 | `[]` | — |
| `isSystem` | `bool` | 否 | `false` | — |
| `status` | `str` | 否 | `"active"` | — |

##### 成功响应

`data` 内容：创建后的角色对象。

---

#### PERM-10 · `PUT /api/permissions/roles/{role_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 更新角色信息 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `role_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "测试角色-修改",
  "description": "修改后的角色说明",
  "menuIds": [
    "1",
    "2"
  ],
  "permissions": [
    "user:list"
  ],
  "status": "active"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |
| `description` | `str \| None` | 否 | `null` | — |
| `menuIds` | `list[str] \| None` | 否 | `null` | — |
| `permissions` | `list[str] \| None` | 否 | `null` | — |
| `status` | `str \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：更新后的角色对象。

---

#### PERM-11 · `DELETE /api/permissions/roles/{role_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 删除角色 — 系统内置角色不可删 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `role_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success}。

---

### 5.9 AI 模型（9 条）

#### MODEL-01 · `GET /api/admin/ai-models`

| 项目 | 内容 |
|---|---|
| 用途 | 查询所有 AI 模型列表 — 含汇总统计（密钥脱敏） |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{models,summary}；密钥脱敏。

---

#### MODEL-02 · `GET /api/admin/ai-models/active`

| 项目 | 内容 |
|---|---|
| 用途 | 查询激活状态的 AI 模型 — 教师可用，只返回非敏感字段 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：活跃模型数组；无敏感密钥。

---

#### MODEL-03 · `POST /api/admin/ai-models/initialize`

| 项目 | 内容 |
|---|---|
| 用途 | 初始化预置 AI 模型(DeepSeek + 豆包) |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success,message} 类初始化结果。

---

#### MODEL-04 · `GET /api/admin/ai-models/{code}`

| 项目 | 内容 |
|---|---|
| 用途 | 根据 code 查询单个 AI 模型配置（密钥脱敏） |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：单个模型配置；密钥脱敏。

---

#### MODEL-05 · `PUT /api/admin/ai-models/{code}`

| 项目 | 内容 |
|---|---|
| 用途 | 更新 AI 模型配置(API Key/状态等) |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "DeepSeek Chat",
  "provider": "deepseek",
  "modelName": "deepseek-chat",
  "baseUrl": "https://api.deepseek.com/v1",
  "apiKey": "sk-test",
  "status": "active",
  "isDefault": true
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |
| `provider` | `str \| None` | 否 | `null` | — |
| `modelName` | `str \| None` | 否 | `null` | — |
| `baseUrl` | `str \| None` | 否 | `null` | — |
| `apiKey` | `str \| None` | 否 | `null` | — |
| `accessKey` | `str \| None` | 否 | `null` | — |
| `secretKey` | `str \| None` | 否 | `null` | — |
| `status` | `str \| None` | 否 | `null` | — |
| `isDefault` | `bool \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：更新后的模型配置；密钥脱敏。

---

#### MODEL-06 · `POST /api/admin/ai-models/{code}/default`

| 项目 | 内容 |
|---|---|
| 用途 | 设置默认 AI 模型 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success,message}。

---

#### MODEL-07 · `GET /api/admin/ai-models/{code}/balance`

| 项目 | 内容 |
|---|---|
| 用途 | 查询 AI 模型余额 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{balance,currency,lastUpdated,status,message?,details?}。

---

#### MODEL-08 · `POST /api/admin/ai-models/{code}/test`

| 项目 | 内容 |
|---|---|
| 用途 | 测试 AI 模型连接 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success,responseTime,message}。

---

#### MODEL-09 · `GET /api/admin/ai-models/{code}/stats`

| 项目 | 内容 |
|---|---|
| 用途 | 查询 AI 模型使用统计 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `code` | `str` | 是 | `"deepseek"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{dailyUsage,monthlyUsage,recentActivity}。

---

### 5.10 AI 批改规则（8 条）

#### RULE-01 · `GET /api/v1/ai-rules`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询 AI 批改规则列表 — 支持状态/可见性/模型类型/关键字过滤；私有规则仅创建人与超管可见 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | — |
| `pageSize` | `int` | 否 | `10` | — |
| `status` | `string` | 否 | `—` | 可选值：active / inactive |
| `visibility` | `string` | 否 | `—` | 可选值：private / public / system |
| `modelType` | `string` | 否 | `—` | — |
| `search` | `string` | 否 | `—` | 规则名模糊搜索 |
| `sort` | `string` | 否 | `"createdAt"` | — |
| `order` | `string` | 否 | `"desc"` | 可选值：asc / desc |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "pageSize": 10,
  "status": "active",
  "visibility": "private",
  "modelType": "deepseek",
  "search": "Python",
  "sort": "createdAt",
  "order": "desc"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,pageSize}。

---

#### RULE-02 · `GET /api/v1/ai-rules/available/list`

| 项目 | 内容 |
|---|---|
| 用途 | 查询可用的 AI 规则(用于下拉选择) — 私有规则仅创建人与超管可见 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `status` | `string` | 否 | `"active"` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "status": "active"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：可见且可用的规则数组。

---

#### RULE-03 · `GET /api/v1/ai-rules/{rule_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 根据 ID 查询 AI 规则 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `rule_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：规则对象。

---

#### RULE-04 · `POST /api/v1/ai-rules`

| 项目 | 内容 |
|---|---|
| 用途 | 创建 AI 批改规则 — 自动注入 createdBy 为当前用户信息 |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> createdBy 由服务端覆盖，客户端不要传；visibility 只能是 private/public/system。

```json
{
  "name": "Python 作业规则",
  "description": "测试规则",
  "modelType": "deepseek",
  "prompt": "请按评分项批改",
  "status": "active",
  "visibility": "private",
  "tags": [
    "Python"
  ],
  "maxScore": 100,
  "criteria": [
    {
      "id": "c1",
      "title": "正确性",
      "maxScore": 60,
      "instructions": "结果正确"
    }
  ]
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str` | 是 | `—` | — |
| `description` | `str` | 否 | `""` | — |
| `modelType` | `str` | 是 | `—` | — |
| `prompt` | `str` | 是 | `—` | — |
| `status` | `str` | 否 | `"active"` | — |
| `visibility` | `AiRuleVisibility` | 否 | `"private"` | 可选值 private / public / system |
| `tags` | `list[str]` | 否 | `[]` | — |
| `maxScore` | `int` | 否 | `100` | — |
| `criteria` | `list[AiRuleCriterion] \| None` | 否 | `null` | — |
| `createdBy` | `dict \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：{id,success}。

---

#### RULE-05 · `POST /api/v1/ai-rules/{rule_id}/update`

| 项目 | 内容 |
|---|---|
| 用途 | 更新 AI 规则 — 仅创建人或超级管理员 |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `rule_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "Python 作业规则（修改）",
  "prompt": "请按照最新评分项批改",
  "status": "active",
  "visibility": "private",
  "maxScore": 100
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |
| `description` | `str \| None` | 否 | `null` | — |
| `modelType` | `str \| None` | 否 | `null` | — |
| `prompt` | `str \| None` | 否 | `null` | — |
| `status` | `str \| None` | 否 | `null` | — |
| `visibility` | `AiRuleVisibility \| None` | 否 | `null` | 可选值 private / public / system |
| `tags` | `list[str] \| None` | 否 | `null` | — |
| `maxScore` | `int \| None` | 否 | `null` | — |
| `criteria` | `list[AiRuleCriterion] \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：{id,success}。

---

#### RULE-06 · `POST /api/v1/ai-rules/{rule_id}/delete`

| 项目 | 内容 |
|---|---|
| 用途 | 硬删除 AI 规则 — 仅创建人或超级管理员 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `rule_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{id,success}。

---

#### RULE-07 · `POST /api/v1/ai-rules/{rule_id}/toggle-status`

| 项目 | 内容 |
|---|---|
| 用途 | 切换 AI 规则状态 — 启用/禁用；仅创建人或超级管理员 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `rule_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{id,status,success}。

---

#### RULE-08 · `POST /api/v1/ai-rules/{rule_id}/copy`

| 项目 | 内容 |
|---|---|
| 用途 | 复制 AI 规则 — 创建副本（副本归属复制者） |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `rule_id` | `int` | 是 | `1` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "name": "Python 作业规则-副本"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `name` | `str \| None` | 否 | `null` | — |

##### 成功响应

`data` 内容：{id,success}。

---

### 5.11 文件（4 条）

#### FILE-01 · `POST /api/upload/files`

| 项目 | 内容 |
|---|---|
| 用途 | 上传文件 — 支持多文件，自动提取文本内容，返回文件URL和文本 |
| 权限 | 登录 |
| Content-Type | `multipart/form-data` |

> **注意：** 允许 jpg/jpeg/png/gif/webp/pdf/doc/docx/txt；单文件最大 20MB；不支持扩展名会被跳过。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是，由客户端自动生成 | `multipart/form-data; boundary=...` | requests 使用 `files=`/`data=` 时不要手动设置，否则可能丢失 boundary |

##### Path 参数

无。

##### Query 参数

无。

##### Form / File 参数

| 参数 | 位置 | 类型 | 必填 | 示例 |
|---|---|---|---|---|
| `files` | File | `list[UploadFile]` | 是 | `@homework.docx` |

`multipart/form-data` 示例：

```text
files=@homework.docx
files=@homework2.docx  # 多文件时重复同名字段
```

##### 成功响应

`data` 内容：{files:[{fileName,fileUrl,fileSize,fileType,textContent}],uploadedCount}。

---

#### FILE-02 · `GET /api/upload/download/{filename}`

| 项目 | 内容 |
|---|---|
| 用途 | 下载文件 — 图片/PDF/TXT 内联显示，其他类型附件下载 |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `filename` | `str` | 是 | `"homework.docx"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：文件二进制；PDF/TXT inline，其余 attachment。

---

#### FILE-03 · `GET /api/upload/preview/{filename}`

| 项目 | 内容 |
|---|---|
| 用途 | 在线预览文件 — 图片/PDF/TXT 直接返回，docx 提取文本转HTML |
| 权限 | 登录 |
| Content-Type | 无请求体 |

> **注意：** 当前 docx 直接返回原文件二进制，并未按路由注释提取为 HTML。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `filename` | `str` | 是 | `"homework.docx"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：支持类型返回文件二进制；不支持类型返回 JSON 元数据。

---

#### FILE-04 · `DELETE /api/upload/delete/{filename}`

| 项目 | 内容 |
|---|---|
| 用途 | 删除上传的文件 — 学生取消上传或离开页面时清理未提交的临时文件（仅限上传根目录内的文件） |
| 权限 | 登录 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `filename` | `str` | 是 | `"homework.docx"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{success,message}。

---

### 5.12 模板（1 条）

#### TPL-01 · `GET /api/v1/templates/{template_type}`

| 项目 | 内容 |
|---|---|
| 用途 | 下载批量导入模板（教师/超级管理员）— 目前支持 user-import 用户导入模板 |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

> **注意：** 当前 template_type 仅支持 user-import；表头为 用户名/姓名/邮箱/学号/手机号。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `template_type` | `str` | 是 | `"user-import"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：XLSX 二进制流。

---

### 5.13 查重（5 条）

#### PLAG-01 · `POST /api/plagiarism/adhoc-check`

| 项目 | 内容 |
|---|---|
| 用途 | 临时查重 — 上传多个 docx/txt/pdf 文件，内存处理，不落盘不写库 |
| 权限 | 超级管理员/教师 |
| Content-Type | `multipart/form-data` |

> **注意：** files 为同名多文件字段；单次最多处理数量由后端配置限制。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是，由客户端自动生成 | `multipart/form-data; boundary=...` | requests 使用 `files=`/`data=` 时不要手动设置，否则可能丢失 boundary |

##### Path 参数

无。

##### Query 参数

无。

##### Form / File 参数

| 参数 | 位置 | 类型 | 必填 | 示例 |
|---|---|---|---|---|
| `passRate` | Form | `int \| None` | 否 | `80` |
| `phraseWeight` | Form | `float \| None` | 否 | `0.6` |
| `topicWeight` | Form | `float \| None` | 否 | `0.4` |
| `files` | File | `list[UploadFile]` | 是 | `@homework.docx` |
| `template_file` | File | `UploadFile \| None` | 否 | `@template.docx` |

`multipart/form-data` 示例：

```text
passRate=80
phraseWeight=0.6
topicWeight=0.4
files=@homework.docx
files=@homework2.docx  # 多文件时重复同名字段
template_file=@template.docx
```

##### 成功响应

`data` 内容：{checkId,results,skipped,total,suspectCount,passRate,...}。

---

#### PLAG-02 · `GET /api/plagiarism/{check_id}/compare`

| 项目 | 内容 |
|---|---|
| 用途 | 对比预览 — 从内存缓存取两份文件的文本和命中片段，不需要保存文档到数据库 |
| 权限 | 超级管理员/教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `check_id` | `str` | 是 | `"check_20260825"` |

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `index_a` | `int` | 是 | `—` | — |
| `index_b` | `int` | 是 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "index_a": 0,
  "index_b": 1
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：两份文件信息、标黄预览、HTML 正文、命中片段。

---

#### PLAG-03 · `DELETE /api/plagiarism/{check_id}/files`

| 项目 | 内容 |
|---|---|
| 用途 | 页面退出时清理临时查重文件：删除该 checkId 的原始 word + 标黄 PDF + 内存缓存。 |
| 权限 | 超级管理员/教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `check_id` | `str` | 是 | `"check_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：清理结果。

---

#### PLAG-04 · `GET /api/plagiarism/{check_id}/report`

| 项目 | 内容 |
|---|---|
| 用途 | 下载查重报告 Excel — 从内存缓存取结果，生成后流式返回 |
| 权限 | 超级管理员/教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `check_id` | `str` | 是 | `"check_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：XLSX 二进制流。

---

#### PLAG-05 · `POST /api/plagiarism/{check_id}/ai-suggestion`

| 项目 | 内容 |
|---|---|
| 用途 | AI 建议 — 结合查重结果和大模型，针对学生作业提出分析和建议。 |
| 权限 | 超级管理员/教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `check_id` | `str` | 是 | `"check_20260825"` |

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `index` | `int` | 是 | `—` | — |
| `compare_index` | `int` | 否 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "index": 0,
  "compare_index": 1
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{suggestion}。

---

### 5.14 操作日志（1 条）

#### LOG-01 · `GET /api/admin/logs`

| 项目 | 内容 |
|---|---|
| 用途 | 分页查询操作日志 — 限超级管理员 |
| 权限 | 超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `page` | `int` | 否 | `1` | >=1 |
| `pageSize` | `int` | 否 | `20` | 1~100 |
| `operator` | `string` | 否 | `—` | — |
| `action` | `string` | 否 | `—` | — |
| `module` | `string` | 否 | `—` | — |
| `keyword` | `string` | 否 | `—` | — |
| `startDate` | `ISO 8601` | 否 | `—` | — |
| `endDate` | `ISO 8601` | 否 | `—` | — |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "page": 1,
  "pageSize": 10,
  "operator": "admin",
  "action": "create",
  "module": "users",
  "keyword": "student",
  "startDate": "2026-08-25T00:00:00+08:00",
  "endDate": "2026-09-01T23:59:59+08:00"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items,total,page,pageSize}。

---

### 5.15 新版多角色助手（15 条）

#### AST-01 · `POST /api/assistant/runs/stream`

| 项目 | 内容 |
|---|---|
| 用途 | 启动一次教师助手运行，以 JSON SSE 流式返回事件。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | `application/json` |

> **注意：** 必须用 fetch/流式客户端；普通 requests 需 stream=True。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |
| `Accept` | 建议 | `text/event-stream` | 用于接收 SSE 流式响应 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> JSON 字段必须用 pageContext（camelCase）；session_id 为 8~64 位字母/数字/下划线/连字符。

```json
{
  "message": "帮我分析这次作业",
  "session_id": "session_20260825",
  "pageContext": "/teacher/assignments"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `message` | `str` | 是 | `—` | 最短1；最长4000 |
| `session_id` | `str` | 是 | `—` | — |
| `pageContext` | `str \| None` | 否 | `null` | 最长200 |

##### 成功响应

`data` 内容：SSE：run.started / route.selected / agent.started / content.delta / run.completed / run.failed 等。

---

#### AST-02 · `GET /api/assistant/runs/{run_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 查询运行状态和详情。跨用户返回 404。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `run_id` | `str` | 是 | `"run_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{runId,status,finalOutput,errorCode,intent,startedAt,finishedAt,steps}。

---

#### AST-03 · `POST /api/assistant/runs/{run_id}/feedback`

| 项目 | 内容 |
|---|---|
| 用途 | 对一次助手运行提交 👍/👎（规划 4.3）。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `run_id` | `str` | 是 | `"run_20260825"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "rating": 1
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `rating` | `Literal[1, -1]` | 是 | `—` | 可选值 1 / -1 |
| `comment` | `str \| None` | 否 | `null` | 最长500 |

##### 成功响应

`data` 内容：{runId,rating,comment}。

---

#### AST-04 · `GET /api/assistant/runs/{run_id}/artifacts`

| 项目 | 内容 |
|---|---|
| 用途 | 列出运行产物（分维度批改草案等，规划 3B.3）。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `run_id` | `str` | 是 | `"run_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{runId,items:[{artifactType,schemaVersion,payload,createdAt}]} 。

---

#### AST-05 · `POST /api/assistant/admin/runs/{run_id}/content-access`

| 项目 | 内容 |
|---|---|
| 用途 | 管理员受控读取运行正文：必须提供授权理由，且每次访问写操作日志。 |
| 权限 | 超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `run_id` | `str` | 是 | `"run_20260825"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "reason": "课程负责人授权审计"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `reason` | `str` | 是 | `—` | 最长500 |

##### 成功响应

`data` 内容：{runId,status,intent,finalOutput,sessionId,ownerUserId}。

---

#### AST-06 · `POST /api/assistant/runs/{run_id}/cancel`

| 项目 | 内容 |
|---|---|
| 用途 | 取消运行。跨用户返回 404。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `run_id` | `str` | 是 | `"run_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{runId,status,message?}。

---

#### AST-07 · `GET /api/assistant/sessions`

| 项目 | 内容 |
|---|---|
| 用途 | 列出当前教师的全部活跃会话。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

> **注意：** 实际支持学生、教师和超级管理员；路由注释中的“当前教师”表述已过时。

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{sessions:[{sessionId,title,status,createdAt,updatedAt}]} 。

---

#### AST-08 · `POST /api/assistant/sessions`

| 项目 | 内容 |
|---|---|
| 用途 | 创建新会话。session_id 服务端生成，不接受客户端传入。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

```json
{
  "title": "Python 第一章作业"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 否 | `"新会话"` | 最长255 |

##### 成功响应

`data` 内容：{sessionId,title}。

---

#### AST-09 · `DELETE /api/assistant/sessions/{session_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 归档会话（软删除）。跨用户 404；系统会话（批改/查重）不可删。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `session_id` | `str` | 是 | `"session_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{sessionId,status:'archived'}。

---

#### AST-10 · `PATCH /api/assistant/sessions/{session_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 重命名会话。跨用户 404；系统会话不可改名。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `session_id` | `str` | 是 | `"session_20260825"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "title": "Python 第一章作业"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `title` | `str` | 是 | `—` | 最长255 |

##### 成功响应

`data` 内容：{sessionId,title}。

---

#### AST-11 · `GET /api/assistant/sessions/{session_id}/messages`

| 项目 | 内容 |
|---|---|
| 用途 | 获取会话全部消息。跨用户返回空列表。 |
| 权限 | 教师/学生/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `session_id` | `str` | 是 | `"session_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{sessionId,messages:[{role,content,runId,createdAt}]} 。

---

#### AST-12 · `POST /api/assistant/approvals`

| 项目 | 内容 |
|---|---|
| 用途 | 保存 Agent 生成的受控写操作草案，不执行任何业务写入。 |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> riskLevel 与 idempotencySeed 虽在请求模型中，但后端会按动作重新计算/覆盖，不应依赖客户端值。

```json
{
  "actionType": "create_assignment_draft",
  "targetType": "assignment",
  "targetId": null,
  "parameters": {
    "title": "作业草稿"
  },
  "summary": "创建作业草稿",
  "riskLevel": "medium",
  "runId": null,
  "ttlSeconds": 900,
  "idempotencySeed": ""
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `actionType` | `str` | 是 | `—` | — |
| `targetType` | `str` | 是 | `—` | 最短1；最长64 |
| `targetId` | `str \| None` | 否 | `null` | — |
| `parameters` | `dict` | 是 | `—` | — |
| `summary` | `str` | 是 | `—` | 最短1；最长1000 |
| `riskLevel` | `str` | 是 | `—` | — |
| `runId` | `str \| None` | 否 | `null` | — |
| `ttlSeconds` | `int` | 否 | `900` | >=1；<=3600 |
| `idempotencySeed` | `str` | 否 | `""` | 最长128 |

##### 成功响应

`data` 内容：审批草案对象；只保存不执行。

---

#### AST-13 · `GET /api/assistant/approvals`

| 项目 | 内容 |
|---|---|
| 用途 | list_action_approvals |
| 权限 | 教师/超级管理员 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

| 参数 | 类型 | 必填 | 默认值 | 可选值/说明 |
|---|---|---|---|---|
| `status` | `string` | 否 | `—` | 可选值：pending / approved / executed / rejected / expired / failed |

Query 示例（为了便于阅读写成对象；实际通过 URL 查询串或 requests 的 `params` 发送）：

```json
{
  "status": "active"
}
```

##### 请求体

无。

##### 成功响应

`data` 内容：{items:[审批对象]}。

---

#### AST-14 · `POST /api/assistant/approvals/{approval_id}/approve`

| 项目 | 内容 |
|---|---|
| 用途 | approve_action |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `approval_id` | `str` | 是 | `"approval_20260825"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "payload": {
    "confirmed": true
  }
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `payload` | `dict` | 是 | `—` | — |

##### 成功响应

`data` 内容：{approvalId,status:'executed',result}。

---

#### AST-15 · `POST /api/assistant/approvals/{approval_id}/reject`

| 项目 | 内容 |
|---|---|
| 用途 | reject_action |
| 权限 | 教师/超级管理员 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `approval_id` | `str` | 是 | `"approval_20260825"` |

##### Query 参数

无。

##### JSON 请求体

```json
{
  "reason": "课程负责人授权审计"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `reason` | `str` | 是 | `—` | 最短1；最长1000 |

##### 成功响应

`data` 内容：拒绝后的审批对象。

---

### 5.16 旧版教师助手（5 条）

#### CHAT-01 · `POST /api/teacher/assistant/chat/stream`

| 项目 | 内容 |
|---|---|
| 用途 | chat_stream |
| 权限 | 教师 |
| Content-Type | `application/json` |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 是 | `application/json` | requests 使用 `json=` 时会自动添加 |
| `Accept` | 建议 | `text/event-stream` | 用于接收 SSE 流式响应 |

##### Path 参数

无。

##### Query 参数

无。

##### JSON 请求体

> session_id 为 8~64 位字母/数字/下划线/连字符。

```json
{
  "message": "帮我分析这次作业",
  "session_id": "session_20260825"
}
```

| 字段 | 类型 | 必填 | 默认值 | 约束/可选值 |
|---|---|---|---|---|
| `message` | `str` | 是 | `—` | — |
| `session_id` | `str` | 是 | `—` | — |

##### 成功响应

`data` 内容：SSE 流。

---

#### CHAT-02 · `GET /api/teacher/assistant/sessions`

| 项目 | 内容 |
|---|---|
| 用途 | 获取当前教师的会话列表 — 每个 session 返回最后一条消息和时间 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{sessions}。

---

#### CHAT-03 · `GET /api/teacher/assistant/sessions/{session_id}/messages`

| 项目 | 内容 |
|---|---|
| 用途 | 获取某个会话的全部消息 — 按时间正序排列 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `session_id` | `str` | 是 | `"session_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{sessionId,messages}。

---

#### CHAT-04 · `DELETE /api/teacher/assistant/sessions/all`

| 项目 | 内容 |
|---|---|
| 用途 | 清空当前教师的全部会话消息 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

无。

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message}。

---

#### CHAT-05 · `DELETE /api/teacher/assistant/sessions/{session_id}`

| 项目 | 内容 |
|---|---|
| 用途 | 删除指定会话的全部消息 |
| 权限 | 教师 |
| Content-Type | 无请求体 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 是 | `Bearer {{token}}` | JWT Access Token |
| `Content-Type` | 否 | — | 没有请求体，不需要设置 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `session_id` | `str` | 是 | `"session_20260825"` |

##### Query 参数

无。

##### 请求体

无。

##### 成功响应

`data` 内容：{message}。

---

### 5.17 静态附件入口（1 项）

#### FILE-05 · `GET /uploads/{saved_name}`

| 项目 | 内容 |
|---|---|
| 用途 | 直接读取已上传的静态附件 |
| 权限 | 无认证 |
| 请求体 | 无 |

##### 请求头

| 请求头 | 必填 | 示例 | 说明 |
|---|---|---|---|
| `Authorization` | 否 | — | 静态文件入口当前无认证 |
| `Content-Type` | 否 | — | GET 请求没有请求体 |

##### Path 参数

| 参数 | 类型 | 必填 | 示例 |
|---|---|---|---|
| `saved_name` | string | 是 | `uuid_homework.docx` |

请求示例：

```http
GET http://localhost:83/uploads/uuid_homework.docx
```

##### 成功响应

文件二进制。该入口由 FastAPI `StaticFiles` 挂载，不带 `/api`；当前知道 URL 即可访问。

---

## 6. 最常用接口的可复制 requests 示例

### 6.1 公共登录并保存 Token

```python
import requests

BASE_URL = "http://localhost:83/api"

resp = requests.post(
    f"{BASE_URL}/v1/auth/login",
    json={
        "usernameOrEmailOrStudentId": "admin",
        "password": "你的密码",
    },
    timeout=15,
)
assert resp.status_code == 200, resp.text
payload = resp.json()
assert payload["code"] == 200
token = payload["data"]["token"]
headers = {"Authorization": f"Bearer {token}"}
```

### 6.2 管理员新增学生（学号必填）

```python
resp = requests.post(
    f"{BASE_URL}/users",
    headers=headers,
    json={
        "username": "student002",
        "email": "student002@example.com",
        "password": "Test@123456",
        "name": "测试学生2",
        "role": "student",
        "studentId": "20260002",
        "phone": "13800000002",
        "status": "active",
    },
    timeout=15,
)
assert resp.status_code == 200, resp.text
student_user_id = resp.json()["data"]["_id"]
```

教师账号不需要学号：把 `role` 改为 `teacher` 并删除 `studentId` 即可。`confirmPassword` 不要发送。

### 6.3 验证学生缺少学号

```python
bad_body = {
    "username": "student_no_id",
    "email": "student_no_id@example.com",
    "password": "Test@123456",
    "name": "无学号学生",
    "role": "student",
}
resp = requests.post(f"{BASE_URL}/users", headers=headers, json=bad_body)
assert resp.status_code == 422
assert resp.json()["code"] == 10001
```

### 6.4 批量导入（注意是裸数组）

```python
rows = [
    {
        "username": "student003",
        "name": "批量学生1",
        "email": "student003@example.com",
        "studentId": "20260003",
        "role": "student",
    }
]
resp = requests.post(f"{BASE_URL}/users/batch-import", headers=headers, json=rows)
assert resp.status_code == 200, resp.text
assert resp.json()["data"]["failureCount"] == 0
```

### 6.5 文件上传

```python
with open("homework.docx", "rb") as f:
    resp = requests.post(
        f"{BASE_URL}/upload/files",
        headers=headers,
        files={"files": ("homework.docx", f, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        timeout=60,
    )
assert resp.status_code == 200, resp.text
attachment = resp.json()["data"]["files"][0]
```

### 6.6 多文件临时查重

```python
with open("a.docx", "rb") as fa, open("b.docx", "rb") as fb:
    files = [
        ("files", ("a.docx", fa, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
        ("files", ("b.docx", fb, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")),
    ]
    resp = requests.post(
        f"{BASE_URL}/plagiarism/adhoc-check",
        headers=headers,
        files=files,
        data={"passRate": "80", "phraseWeight": "0.6", "topicWeight": "0.4"},
        timeout=300,
    )
assert resp.status_code == 200, resp.text
check_id = resp.json()["data"]["checkId"]
```

### 6.7 下载 Excel 模板

```python
resp = requests.get(
    f"{BASE_URL}/v1/templates/user-import",
    headers=headers,
    timeout=30,
)
assert resp.status_code == 200
assert "spreadsheetml" in resp.headers.get("Content-Type", "")
with open("user-import_template.xlsx", "wb") as f:
    f.write(resp.content)
```

### 6.8 SSE 流式助手

```python
with requests.post(
    f"{BASE_URL}/assistant/runs/stream",
    headers={**headers, "Accept": "text/event-stream"},
    json={
        "message": "帮我分析本周作业完成情况",
        "session_id": "session_20260825",
        "pageContext": "/teacher/assignments",
    },
    stream=True,
    timeout=(10, 120),
) as resp:
    assert resp.status_code == 200, resp.text
    for line in resp.iter_lines(decode_unicode=True):
        if line.startswith("data:"):
            print(line[5:].strip())
```

---

## 7. 推荐的接口测试变量链

```text
超级管理员登录 → admin_token
管理员新增教师/学生 → teacher_id / student_user_id
教师登录 → teacher_token
教师创建班级 → class_id / invite_code
教师创建 AI 规则 → rule_id
教师创建并发布作业 → assignment_id
学生登录并加入班级 → student_token
学生上传附件 → saved_filename / file_url
学生提交作业 → submission_id / grading_run_id
教师批改 → review_result
临时查重 → check_id
助手创建会话 → session_id → run_id → approval_id
```

不要把数据库现成 ID 写死在 Excel。创建或查询后保存变量，再给后续接口引用。

---

## 8. Excel / pytest 数据驱动用例字段

| 列名 | 示例 |
|---|---|
| `case_id` | `USER-05-001` |
| `title` | `新增学生成功` |
| `method` | `POST` |
| `path` | `/api/users` |
| `role` | `superadmin` |
| `path_params` | `{}` |
| `query` | `{}` |
| `headers` | `{"Authorization":"Bearer ${admin_token}"}` |
| `body` | `{"username":"student002",...}` |
| `expected_http` | `200` |
| `expected_code` | `200` |
| `assertions` | `data.role=student; data.studentId=20260002` |
| `extract` | `student_user_id=data._id` |
| `cleanup` | `DELETE /api/users/${student_user_id}` |

### 8.1 `POST /api/users` 最少测试集

| 用例 | 关键变化 | 预期 |
|---|---|---|
| 创建学生成功 | role=student + studentId | HTTP 200 / code 200 |
| 学生缺少学号 | 删除 studentId | HTTP 422 / code 10001 |
| 创建教师成功 | role=teacher，不传 studentId | HTTP 200 |
| 用户名过短 | username 只有 1 个字符 | HTTP 422 |
| 密码过短 | password 少于 6 位 | HTTP 422 |
| 邮箱格式错误 | email=abc | HTTP 422 |
| 手机号格式错误 | phone=123 | HTTP 422 |
| 非法角色 | role=admin | HTTP 422 |
| 非法状态 | status=enabled | HTTP 422 |
| 用户名/邮箱/学号重复 | 重复发起 | HTTP 409 / code 10009 |
| 未登录 | 不带 Authorization | HTTP 401 |
| 教师越权 | 使用 teacher_token | HTTP 403 |

---

## 9. 前后端已经对齐的关键改动

- 已彻底删除自行注册入口及旧版认证端点。
- 管理员新增用户统一使用 `POST /api/users`；角色修改统一使用 `PATCH /api/users/{id}`，不再调用不存在的多角色 PUT 接口。
- 创建用户后端已校验用户名、邮箱、密码、角色、状态、手机号，并对学生强制要求学号。
- 用户状态前后端都包含 `active/inactive/locked`。
- 用户列表已限制为超级管理员，并补上 status 过滤。
- 模板下载 `GET /api/v1/templates/user-import` 已补后端实现。
- 班级、作业、批改、看板、菜单/角色、AI 规则的主要角色/归属权限已收紧。

---

## 10. 当前代码仍存在的接口不一致与风险

这些不是文档猜测，而是当前提交中仍可看到的真实差异。写测试时应把它们单独标成“已知缺陷”，不要把错误行为当成正式契约。

| 优先级 | 问题 | 当前影响 | 建议 |
|---|---|---|---|
| P0 | 教师可调用批量导入，且数组项 role 未限制 | 教师可直接传 role=superadmin/teacher；批量导入也没有使用 UserCreate 校验 | 教师调用时后端强制 role=student；超管才允许指定角色，并为每项复用严格 Schema |
| P1 | 旧版 `/api/teacher/assistant/*` 5 条路由仍在后端 | 当前 frontend/src 全仓库无这些路径引用；审计报告称“仍在使用”与代码扫描不符 | 确认无外部客户端后删除 chat router/CRUD；若保留则标成兼容 API 并补调用证据 |
| P1 | `GET /api/users/{id}` 只要求登录 | 任意学生/教师可按 ID 查询其他用户基础资料 | 限制为 superadmin 或仅本人；需要教师选学生时另建最小字段搜索接口 |
| P1 | 文件归属未建模 | 任意登录用户知道 filename 后可下载/预览/删除；`/uploads/*` 甚至无认证 | 增加文件所有权/业务引用校验，或改签名 URL |
| P1 | 作业创建/更新缺少完整业务校验 | 未校验起止时间、班级归属；无效班级 ID 会被静默跳过；status Schema 也未限枚举 | 增加 Literal/时间校验、教师班级归属校验和空班级拒绝 |
| P2 | 角色页面传 code，但角色列表后端忽略 | 按角色编码搜索按钮没有实际效果 | 后端实现 code 过滤，或前端去掉该筛选 |
| P2 | 班级学生列表前端传 sortField/sortOrder，后端忽略 | 页面选择排序后顺序不变 | 后端实现白名单排序，或前端删除排序参数 |
| P2 | 若干前端类型字段不等于有效 Query | AssignmentQueryParams 声明 teacherName 但后端不处理；缺少实际支持的 isExpired；学生详情发送 classId 但后端忽略 | 统一 TS 类型与本文第 5 节有效参数 |
| P2 | 批改查询类型声明 minScore/maxScore，后端忽略 | 未来页面一旦传值不会筛选 | 实现后端筛选或删除类型字段 |
| P2 | AI 规则查询类型声明 tags，后端忽略 | tags 查询不生效 | 实现 tags 过滤或删除该字段 |
| P2 | 修改密码后端没有新密码长度限制 | 绕过前端可提交极短密码 | ChangePasswordRequest 给 newPassword/confirmPassword 加 min_length=6 |
| P2 | 教师评分没有分数上下界 | 可绕过前端提交负数或超满分 | 按 aiRule.maxScore 做服务端范围校验 |
| P3 | ClassUpdate 中 status 字段重复声明 | 运行时通常只保留一个，功能影响小，但会误导维护 | 删除重复定义并改为 Literal |

---

## 11. 文档维护规则

每次前后端接口改动后至少完成以下检查：

1. 用 `rg '@router\.(get|post|put|patch|delete)' backend_python/app/routers` 重新统计后端路由。
2. 扫描 `frontend/src/api`、页面中的裸 `fetch/XHR/window.open`，不能只看 API 封装目录。
3. 对每条接口核对方法、完整路径、Path、Query、JSON/Form/File、权限、响应和实际页面调用。
4. 前端声明但后端不读取的字段不得写成“支持”；后端存在但前端无引用的接口需说明运维/外部用途，否则列入删除候选。
5. 删除/新增路由后同步更新接口总数、编号、pytest 契约测试与这份文档的源码提交号。

> 本文最后核对提交：[`8ac2f28`](https://github.com/wenliu3/ai-smart-homework-review/commit/8ac2f28c9bb76b581737fdea9306304f9cac80d2)。若仓库 HEAD 已变化，应重新审计，不要继续沿用本版参数。

