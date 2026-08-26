# pytest + Requests 接口自动化测试完整学习文档（2026 新版）

> 适合阶段：已经会用 Postman 发送请求、写基础断言和运行集合，准备学习 Python 代码化接口自动化。  
> 更新时间：2026-08-20  
> 贯穿案例：AI 智能作业批改系统（登录、发布作业、提交附件、异步批改、权限校验）

---

## 0. 先看结论：你现在学它正合适

Postman 适合接口调试、快速验证和展示；`pytest + Requests` 更适合把大量接口用例写成代码，进行复用、批量执行、版本管理、持续集成和长期维护。

你已经学过 Postman，不需要重新学习一遍 HTTP。重点是把原来的操作转换成 Python：

| Postman | pytest + Requests |
| --- | --- |
| Collection | 一个接口自动化项目 |
| Folder | 测试目录、模块或 marker |
| Request | `requests.get/post/...` 或 API 封装 |
| Environment | `.env.test`、环境变量、Settings |
| Collection Variable | fixture 返回的数据 |
| Pre-request Script | fixture、辅助函数 |
| Tests 脚本 | Python `assert` |
| Runner | `pytest` 命令行 |
| CSV/JSON 数据驱动 | `@pytest.mark.parametrize` 或读取数据文件 |
| Newman | `python -m pytest` + CI |
| Postman 报告 | JUnit XML、pytest-html、CI 报告 |

建议学习顺序：

1. 用 Requests 直接写 3～5 个接口；
2. 加入 pytest 的断言、fixture、参数化；
3. 用 Session 和环境变量处理登录鉴权；
4. 当用例达到 10～20 条时再做项目分层；
5. 最后接入报告、CI 和并行。

不要一开始就搭非常复杂的“测试框架”。先能独立写出稳定用例，再工程化。

---

## 1. 2026 版本基线

截至 2026-08-20，本教程采用：

| 组件 | 版本 | 用途 |
| --- | ---: | --- |
| Python | 推荐 3.12 或 3.13 | 学习和运行 |
| pytest | 9.1.1 | 测试发现、fixture、参数化、执行与报告 |
| Requests | 2.34.2 | 发送同步 HTTP 请求 |
| python-dotenv | 1.2.3 | 读取本地测试环境配置 |
| jsonschema | 4.26.0 | 可选：响应 JSON 结构校验 |
| pytest-html | 4.2.0 | 可选：HTML 报告 |
| pytest-xdist | 3.8.0 | 可选：多进程并行 |

pytest 9.1.1 和 Requests 2.34.2 都要求 Python 3.10 以上。你如果已有 Python 3.12，可以直接使用。

### 1.1 与旧教程相比的变化

1. 使用 pytest 9 原生 TOML 配置 `[tool.pytest]`。
2. 开启 pytest 9 严格模式，尽早发现 marker、参数 ID 和配置拼写错误。
3. 新项目采用官方推荐的 `--import-mode=importlib`。
4. pytest 9 已内置 `subtests`，不必安装旧的 `pytest-subtests` 插件。
5. 所有 HTTP 请求显式设置超时。
6. 默认保留 HTTPS 证书校验，不把 `verify=False` 当常规方案。
7. 测试数据强调隔离、唯一化和清理，为并行执行做准备。

`pytest.ini` 与 `[tool.pytest.ini_options]` 仍受支持，并非不能用。只是 pytest 9 已支持原生 TOML 类型，本文采用更新的 `[tool.pytest]`；二者不能同时配置。

---

## 2. pytest、Requests 分别负责什么

### 2.1 Requests

Requests 相当于代码里的 Postman 请求区，负责：

- GET、POST、PUT、PATCH、DELETE；
- Query、Header、Cookie、JSON、表单、文件；
- 获取状态码、响应头、响应体、耗时；
- 复用 Cookie、连接和默认 Header。

### 2.2 pytest

pytest 负责：

- 自动发现测试；
- 执行普通 `assert`；
- 用 fixture 准备环境、登录和清理数据；
- 用参数化生成多条用例；
- 分类、筛选和重跑失败用例；
- 生成测试结果并接入 CI。

### 2.3 配合关系

```text
准备数据/鉴权 → Requests 发送请求 → 获得 Response
                     ↓
      pytest 校验状态码、响应头、业务字段和副作用
                     ↓
              fixture 清理测试数据
```

---

## 3. Windows 环境搭建

### 3.1 创建项目和虚拟环境

PowerShell：

```powershell
mkdir api_autotest
cd api_autotest
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

如 PowerShell 阻止激活：

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

CMD：

```bat
.venv\Scripts\activate.bat
```

### 3.2 安装依赖

```powershell
python -m pip install --upgrade pip
python -m pip install pytest==9.1.1 requests==2.34.2 python-dotenv==1.2.3
```

学到结构校验、报告和并行时再安装：

```powershell
python -m pip install jsonschema==4.26.0 pytest-html==4.2.0 pytest-xdist==3.8.0
```

检查：

```powershell
python --version
python -m pytest --version
python -c "import requests; print(requests.__version__)"
python -m pip check
```

建议使用 `python -m pytest`，确保 pytest 来自当前虚拟环境。

### 3.3 requirements.txt

```text
pytest==9.1.1
requests==2.34.2
python-dotenv==1.2.3
jsonschema==4.26.0
pytest-html==4.2.0
pytest-xdist==3.8.0
```

安装：

```powershell
python -m pip install -r requirements.txt
```

固定直接依赖版本能让本地和 CI 保持一致。升级后先跑完整回归，再提交版本修改。

---

## 4. 第一条 pytest + Requests 用例

新建 `tests/test_health.py`：

```python
import requests


BASE_URL = "http://127.0.0.1:8000"


def test_health_check():
    # Arrange
    url = f"{BASE_URL}/health"

    # Act
    response = requests.get(url, timeout=(3.05, 10))

    # Assert
    assert response.status_code == 200, response.text
    assert response.headers["Content-Type"].startswith("application/json")
    assert response.json()["status"] == "ok"
```

运行：

```powershell
python -m pytest -v
```

这里采用 AAA：

- Arrange：准备请求数据；
- Act：调用接口；
- Assert：检查结果。

`response.text` 作为状态码断言的错误信息，能在失败时看到服务端返回。如果项目没有 `/health`，换成一个不会修改数据的真实 GET 接口。

---

## 5. Requests 必会内容

### 5.1 常用方法

```python
import requests

base_url = "http://127.0.0.1:8000/api/v1"
timeout = (3.05, 10)

response = requests.get(
    f"{base_url}/assignments",
    params={"page": 1, "page_size": 20},
    timeout=timeout,
)

response = requests.post(
    f"{base_url}/assignments",
    json={"title": "英语作文练习", "description": "完成一篇作文"},
    timeout=timeout,
)

response = requests.put(
    f"{base_url}/assignments/1001",
    json={"title": "更新标题", "description": "更新描述"},
    timeout=timeout,
)

response = requests.patch(
    f"{base_url}/assignments/1001",
    json={"title": "只修改标题"},
    timeout=timeout,
)

response = requests.delete(
    f"{base_url}/assignments/1001",
    timeout=timeout,
)
```

### 5.2 Path、Query、Header、Body

```text
GET /api/v1/assignments/1001?include_statistics=true
```

- `1001`：Path；
- `include_statistics=true`：Query；
- `Authorization`、`Content-Type`：Header；
- POST/PUT/PATCH 通常还有 Body。

```python
assignment_id = 1001

response = requests.get(
    f"{base_url}/assignments/{assignment_id}",
    params={"include_statistics": "true"},
    headers={"Authorization": "Bearer test-token"},
    timeout=(3.05, 10),
)
```

### 5.3 `json=` 与 `data=`

JSON：

```python
response = requests.post(
    f"{base_url}/auth/login",
    json={"username": "teacher01", "password": "example-password"},
    timeout=(3.05, 10),
)
```

普通表单：

```python
response = requests.post(
    f"{base_url}/auth/login",
    data={"username": "teacher01", "password": "example-password"},
    timeout=(3.05, 10),
)
```

判断规则：

- `application/json`：`json=`；
- `application/x-www-form-urlencoded`：`data=`；
- `multipart/form-data`：通常 `files=`，可配合 `data=`；
- 必须看接口契约，不能因为是 POST 就固定选一种。

### 5.4 Response 常用属性

```python
response.status_code
response.headers
response.text
response.content
response.json()
response.elapsed
response.url
response.request.method
response.request.url
response.request.headers
response.request.body
```

注意：

1. `response.json()` 成功只说明响应体是合法 JSON，不代表 HTTP 成功；
2. 204 一般无 Body，调用 `response.json()` 可能抛 `JSONDecodeError`；
3. 先校验预期状态码，再按契约解析响应体；
4. 不要把含 Token、密码的完整请求头和请求体打印进日志。

### 5.5 必须设置 timeout

Requests 默认没有请求超时，服务异常时可能长期卡住：

```python
response = requests.get(url, timeout=(3.05, 10))
```

- 3.05 秒：连接超时；
- 10 秒：读取超时。

读取超时并不是严格的“整个请求最多 10 秒”。响应耗时断言另写：

```python
assert response.elapsed.total_seconds() < 2.0
```

耗时易受网络、测试环境和冷启动影响。只有需求有明确 SLA 或环境稳定时，才把严格阈值作为功能断言。

### 5.6 常见异常

- `requests.exceptions.ConnectionError`：连接失败；
- `ConnectTimeout`：连接超时；
- `ReadTimeout`：读取超时；
- `Timeout`：超时父类；
- `SSLError`：TLS/证书错误；
- `JSONDecodeError`：响应不是合法 JSON；
- `HTTPError`：调用 `raise_for_status()` 后遇到 4xx/5xx。

接口自动化一般让这些异常直接使测试失败，保留堆栈。不要写一个巨大的 `except Exception` 后静默忽略。

### 5.7 `raise_for_status()`

在“准备条件必须成功”的 fixture 中可以使用：

```python
response = requests.post(login_url, json=payload, timeout=(3.05, 10))
response.raise_for_status()
```

正式用例更适合精确断言：

```python
assert response.status_code == 401, response.text
```

负向用例本就期待 400、401、403、404、409、422，直接 `raise_for_status()` 会阻止后续错误响应校验。

### 5.8 HTTPS 证书校验

不要长期使用：

```python
# 不推荐作为常规方案
requests.get(url, verify=False)
```

`verify=False` 会跳过证书与主机名校验。内部测试证书应使用 CA 文件：

```python
requests.get(
    url,
    verify="certs/test-ca.pem",
    timeout=(3.05, 10),
)
```

也可以设置 `REQUESTS_CA_BUNDLE`。

---

## 6. Session：登录接口自动化的核心

`requests.Session` 可以复用 Cookie、默认 Header、认证配置和 TCP 连接：

```python
import requests


with requests.Session() as session:
    session.headers.update({"Accept": "application/json"})

    login_response = session.post(
        "http://127.0.0.1:8000/api/v1/auth/login",
        json={"username": "teacher01", "password": "example-password"},
        timeout=(3.05, 10),
    )
    assert login_response.status_code == 200, login_response.text

    token = login_response.json()["access_token"]
    session.headers.update({"Authorization": f"Bearer {token}"})

    response = session.get(
        "http://127.0.0.1:8000/api/v1/assignments",
        timeout=(3.05, 10),
    )
    assert response.status_code == 200, response.text
```

注意：

- Session 不会自动提供全局 timeout，仍要传；
- JWT 通常放在 `Authorization: Bearer <token>`；
- Cookie 登录时 Session 会自动保存服务端 Cookie；
- Token 不写死在代码，不提交到 Git；
- 工程项目可在自定义 Client 中统一补 timeout。

---

## 7. pytest 基础

### 7.1 测试发现

pytest 默认发现：

- `test_*.py` 或 `*_test.py`；
- 以 `test_` 开头的函数；
- 以 `Test` 开头、没有自定义 `__init__` 的类；
- 测试类中以 `test_` 开头的方法。

```text
tests/
├── test_health.py
├── auth/
│   └── test_login.py
└── assignments/
    ├── test_create_assignment.py
    └── test_get_assignment.py
```

pytest 不要求继承 `unittest.TestCase`：

```python
def test_addition():
    assert 1 + 1 == 2
```

### 7.2 assert

```python
body = {"id": 1001, "title": "英语作文练习"}
assert body["title"] == "数学作业"
```

失败时 pytest 会显示实际值与期望值。接口断言可增加上下文：

```python
assert response.status_code == 201, (
    f"期望 201，实际 {response.status_code}\n"
    f"响应体：{response.text[:1000]}"
)
```

### 7.3 常用命令

```powershell
python -m pytest
python -m pytest -v
python -m pytest tests/auth/test_login.py
python -m pytest tests/auth/test_login.py::test_login_success
python -m pytest -k "login and not locked"
python -m pytest -m smoke
python -m pytest -x
python -m pytest --maxfail=2
python -m pytest --last-failed
python -m pytest --failed-first
python -m pytest --collect-only -q
python -m pytest --durations=10
python -m pytest --pdb
```

`-s` 关闭输出捕获，适合临时看 `print`，不建议长期依赖。

---

## 8. fixture：准备与清理

fixture 是 pytest 的“测试前准备 + 测试后清理”机制：

```python
import pytest


@pytest.fixture()
def teacher_token():
    return "a-token-created-for-test"


def test_get_profile(teacher_token):
    assert teacher_token
```

测试函数只写 fixture 名，pytest 自动注入，不要手动调用测试函数。

### 8.1 fixture scope

| scope | 创建次数 | 常见用途 |
| --- | --- | --- |
| `function` | 每条测试一次，默认 | 独立客户端、临时数据 |
| `class` | 每个测试类一次 | 类内共享资源 |
| `module` | 每个文件一次 | 模块资源 |
| `package` | 每个测试包一次 | 包级环境 |
| `session` | 整次运行一次 | 配置、可复用 Token |

不要为了速度把所有 fixture 都设为 `session`。共享可变对象越多，测试越容易互相污染。

### 8.2 yield 清理

```python
@pytest.fixture()
def created_assignment(teacher_client):
    response = teacher_client.post(
        "/api/v1/assignments",
        json={"title": "fixture 创建的作业"},
    )
    assert response.status_code == 201, response.text
    assignment = response.json()

    yield assignment

    response = teacher_client.delete(
        f"/api/v1/assignments/{assignment['id']}"
    )
    assert response.status_code in {204, 404}, response.text
```

`yield` 前准备，`yield` 后清理；测试断言失败后仍会执行清理。

### 8.3 conftest.py

共享 fixture 放 `tests/conftest.py`。测试文件无需 `import conftest`，pytest 会按目录层级自动发现。

`fixture 'xxx' not found` 时检查：

1. 名字是否拼错；
2. `conftest.py` 是否在当前测试目录或父目录；
3. 文件名是否正确；
4. fixture 所在模块导入时是否已报错。

---

## 9. 参数化：一份逻辑，多组用例

```python
import pytest


@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        pytest.param(
            {"username": "", "password": "abc123"},
            422,
            id="empty-username",
        ),
        pytest.param(
            {"username": "teacher01", "password": ""},
            422,
            id="empty-password",
        ),
        pytest.param(
            {"username": "not-exist", "password": "wrong"},
            401,
            id="invalid-credential",
        ),
    ],
)
def test_login_invalid(anonymous_client, payload, expected_status):
    response = anonymous_client.post("/api/v1/auth/login", json=payload)
    assert response.status_code == expected_status, response.text
```

这会生成三条独立测试，便于报告、单独重跑、`--last-failed` 和并行。

ID 应简短、唯一、表达场景，且不包含密码或 Token。只有步骤相同、输入和期望不同的场景才参数化；流程完全不同就拆成不同函数。

pytest 不会复制 dict/list 参数。若测试要修改，先复制：

```python
request_payload = payload.copy()
```

---

## 10. marker、skip、xfail、subtests

### 10.1 marker

```python
@pytest.mark.smoke
@pytest.mark.auth
def test_login_success():
    ...
```

```powershell
python -m pytest -m smoke
python -m pytest -m "smoke and not upload"
```

自定义 marker 必须在配置中注册；严格模式会把拼写错误直接报错。

### 10.2 skip 与 xfail

```python
@pytest.mark.skip(reason="测试环境暂未部署文件预览服务")
def test_preview_attachment():
    ...


@pytest.mark.xfail(
    reason="BUG-128：重复提交暂未返回 409",
    strict=True,
)
def test_duplicate_submission_returns_409():
    ...
```

skip 用于当前环境确实无法执行；不要用它隐藏普通失败。`strict=True` 使意外 XPASS 也失败，提醒更新已修复缺陷。

### 10.3 pytest 9 内置 subtests

```python
def test_assignment_detail(teacher_client, subtests):
    response = teacher_client.get("/api/v1/assignments/1001")
    assert response.status_code == 200, response.text
    body = response.json()

    with subtests.test("title"):
        assert body["title"] == "英语作文练习"

    with subtests.test("status"):
        assert body["status"] == "published"
```

选择：

- 不同输入产生不同用例：参数化；
- 同一次请求的多个相关检查，希望继续报告：subtests；
- 初学阶段仍以普通 `assert` 和参数化为主。

---

## 11. 一条接口用例应该断言什么

### 11.1 HTTP 层

```python
assert response.status_code == 201, response.text
assert response.headers["Content-Type"].startswith("application/json")
```

契约明确 201 时，不要宽泛写 `status_code in {200, 201}`。

### 11.2 结构层

```python
body = response.json()
assert isinstance(body, dict)
assert isinstance(body["id"], int)
assert isinstance(body["title"], str)
assert isinstance(body["attachments"], list)
```

### 11.3 业务字段层

```python
assert body["title"] == request_payload["title"]
assert body["status"] == "published"
assert body["creator"]["role"] == "teacher"
```

### 11.4 副作用层

创建后再查询：

```python
create_response = teacher_client.post("/api/v1/assignments", json=payload)
assert create_response.status_code == 201, create_response.text

assignment_id = create_response.json()["id"]
detail_response = teacher_client.get(
    f"/api/v1/assignments/{assignment_id}"
)
assert detail_response.status_code == 200, detail_response.text
assert detail_response.json()["title"] == payload["title"]
```

删除后可再次查询并期待 404；提交后可查询状态是否变成 `submitted`。

### 11.5 避免整个 JSON 完全相等

动态 ID、时间戳、排序变化和新增兼容字段会让全量比较很脆弱。只比较契约要求稳定的字段；动态字段检查类型、格式或范围。

错误响应优先断言状态码和稳定错误码：

```python
assert response.status_code == 401
assert response.json()["code"] == "INVALID_CREDENTIALS"
```

中文 message 若经常调整，可只检查非空或关键词。

---

## 12. 用例设计与独立性

以“教师发布作业”为例：

| 类型 | 示例 | 常见预期 |
| --- | --- | --- |
| 正常 | 合法标题、班级、评分规则 | 201 |
| 必填 | 缺少标题 | 422 或契约状态 |
| 边界 | 标题恰好最大长度 | 201 |
| 越界 | 标题超过最大长度 | 422 |
| 鉴权 | 无 Token | 401 |
| 权限 | 学生 Token 发布 | 403 |
| 关联资源 | 班级 ID 不存在 | 404/422 |
| 冲突 | 不允许的重复发布 | 409 |
| 文件 | 合法附件 | 成功 |
| 文件异常 | 类型、空文件、过大 | 400/413/415 等 |
| 数据一致性 | 创建后查询详情 | 字段一致 |

状态码必须以实际契约为准。FastAPI 请求体验证常见 422，但项目也可能统一转换成 400。

推荐测试名：

```python
def test_teacher_can_publish_assignment():
    ...


def test_student_cannot_publish_assignment():
    ...


def test_publish_without_title_returns_422():
    ...
```

不要依赖顺序：

1. `test_01_create` 创建；
2. `test_02_get` 依赖全局 ID；
3. `test_03_delete` 再依赖前两条。

只运行第二条、并行执行或第一条失败时，后面都会失效。正确做法是每条测试通过 fixture 自己准备数据并清理；不可分割的业务工作流可写成一条 E2E 测试。

使用唯一数据降低冲突：

```python
from uuid import uuid4

title = f"接口自动化-{uuid4().hex[:8]}"
```

---

## 13. 从脚本升级成可维护项目

### 13.1 推荐目录

```text
api_autotest/
├── framework/
│   ├── __init__.py
│   ├── client.py
│   ├── settings.py
│   ├── assertions.py
│   └── apis/
│       ├── __init__.py
│       ├── auth_api.py
│       └── assignment_api.py
├── data/
│   └── login_invalid_cases.json
├── schemas/
│   └── assignment_detail_schema.py
├── tests/
│   ├── conftest.py
│   ├── auth/
│   │   └── test_login.py
│   └── assignments/
│       ├── test_create_assignment.py
│       └── test_assignment_permission.py
├── reports/
├── .env.example
├── .env.test
├── .gitignore
├── pyproject.toml
└── requirements.txt
```

各层职责：

| 层 | 负责 | 不负责 |
| --- | --- | --- |
| `client.py` | Base URL、Session、Token、超时 | 具体业务断言 |
| `apis/` | 接口路径和请求参数 | 保存全局测试状态 |
| `settings.py` | 读取、校验环境配置 | 写死真实账号 |
| `assertions.py` | 少量通用断言 | 过度封装全部业务断言 |
| `tests/` | 测试场景和业务断言 | 重复拼 URL、重复登录 |
| `data/` | 非敏感测试数据 | 存密码、Token |
| `schemas/` | JSON Schema | 代替业务断言 |

### 13.2 pytest 9 原生 pyproject.toml

```toml
[tool.pytest]
minversion = "9.0"
testpaths = ["tests"]
python_files = ["test_*.py"]
python_classes = ["Test*"]
python_functions = ["test_*"]
addopts = ["-ra", "--import-mode=importlib"]
strict = true
markers = [
    "api: 接口测试",
    "smoke: 核心冒烟测试",
    "regression: 完整回归测试",
    "auth: 登录与鉴权测试",
    "permission: 权限测试",
    "upload: 文件上传测试",
    "slow: 执行时间较长",
    "serial: 不能并行执行",
]
log_cli = true
log_cli_level = "INFO"
junit_suite_name = "ai_grading_api_tests"
```

说明：

- `strict = true` 是 pytest 9 严格模式；
- 这里固定 pytest 版本，因此可整体开启；
- 若不锁版本，可分别开启 `strict_config`、`strict_markers`、`strict_parametrization_ids`、`strict_xfail`；
- `importlib` 模式较少修改 `sys.path`；
- 从项目根目录运行 `python -m pytest`。

### 13.3 环境变量

`.env.example` 可以提交：

```dotenv
BASE_URL=http://127.0.0.1:8000
TEACHER_USERNAME=replace-me
TEACHER_PASSWORD=replace-me
STUDENT_USERNAME=replace-me
STUDENT_PASSWORD=replace-me
VERIFY_TLS=true
CONNECT_TIMEOUT=3.05
READ_TIMEOUT=10
```

复制为本地 `.env.test` 后填写测试账号。`.env.test` 不提交。

`.gitignore`：

```gitignore
.venv/
__pycache__/
.pytest_cache/
.env.test
reports/
*.pyc
```

不要把生产账号、真实 Token、私钥放入项目；写操作只能指向经过授权的测试环境。

### 13.4 Settings 完整示例

`framework/settings.py`：

```python
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(PROJECT_ROOT / ".env.test")


def required_env(name: str) -> str:
    value = os.getenv(name)
    if value is None or not value.strip():
        raise RuntimeError(f"缺少必需环境变量：{name}")
    return value.strip()


def env_bool(name: str, default: bool = True) -> bool:
    raw = os.getenv(name, str(default)).strip().lower()
    if raw in {"1", "true", "yes", "on"}:
        return True
    if raw in {"0", "false", "no", "off"}:
        return False
    raise RuntimeError(f"{name} 不是合法布尔值：{raw}")


@dataclass(frozen=True, slots=True)
class Settings:
    base_url: str
    teacher_username: str
    teacher_password: str
    student_username: str
    student_password: str
    verify_tls: bool
    timeout: tuple[float, float]

    @classmethod
    def from_env(cls) -> "Settings":
        base_url = required_env("BASE_URL").rstrip("/")
        if not base_url.startswith(("http://", "https://")):
            raise RuntimeError("BASE_URL 必须以 http:// 或 https:// 开头")

        return cls(
            base_url=base_url,
            teacher_username=required_env("TEACHER_USERNAME"),
            teacher_password=required_env("TEACHER_PASSWORD"),
            student_username=required_env("STUDENT_USERNAME"),
            student_password=required_env("STUDENT_PASSWORD"),
            verify_tls=env_bool("VERIFY_TLS", default=True),
            timeout=(
                float(os.getenv("CONNECT_TIMEOUT", "3.05")),
                float(os.getenv("READ_TIMEOUT", "10")),
            ),
        )
```

### 13.5 通用 ApiClient

`framework/client.py`：

```python
from __future__ import annotations

from typing import Any

import requests
from requests import Response


class ApiClient:
    def __init__(
        self,
        base_url: str,
        *,
        timeout: tuple[float, float] = (3.05, 10),
        verify_tls: bool | str = True,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.session = requests.Session()
        self.session.verify = verify_tls
        self.session.headers.update({"Accept": "application/json"})

    def set_bearer_token(self, token: str) -> None:
        self.session.headers.update(
            {"Authorization": f"Bearer {token}"}
        )

    def request(
        self,
        method: str,
        path: str,
        **kwargs: Any,
    ) -> Response:
        url = f"{self.base_url}/{path.lstrip('/')}"
        kwargs.setdefault("timeout", self.timeout)
        return self.session.request(method, url, **kwargs)

    def get(self, path: str, **kwargs: Any) -> Response:
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> Response:
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs: Any) -> Response:
        return self.request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs: Any) -> Response:
        return self.request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs: Any) -> Response:
        return self.request("DELETE", path, **kwargs)

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "ApiClient":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()
```

Client 只处理公共传输问题：Base URL、Session、默认 Header、Token、timeout、TLS 和关闭连接。不要在这里写“发布作业必须返回 201”这样的业务断言。

### 13.6 API 业务封装

`framework/apis/auth_api.py`：

```python
from requests import Response

from framework.client import ApiClient


class AuthApi:
    def __init__(self, client: ApiClient) -> None:
        self.client = client

    def login(self, username: str, password: str) -> Response:
        return self.client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": password},
        )
```

`framework/apis/assignment_api.py`：

```python
from typing import Any

from requests import Response

from framework.client import ApiClient


class AssignmentApi:
    def __init__(self, client: ApiClient) -> None:
        self.client = client

    def create(self, payload: dict[str, Any]) -> Response:
        return self.client.post(
            "/api/v1/assignments",
            json=payload,
        )

    def get_detail(self, assignment_id: int) -> Response:
        return self.client.get(
            f"/api/v1/assignments/{assignment_id}"
        )

    def list(
        self,
        *,
        page: int = 1,
        page_size: int = 20,
    ) -> Response:
        return self.client.get(
            "/api/v1/assignments",
            params={"page": page, "page_size": page_size},
        )

    def delete(self, assignment_id: int) -> Response:
        return self.client.delete(
            f"/api/v1/assignments/{assignment_id}"
        )
```

路径、字段要按真实后端调整。示例假设登录返回 `access_token`，创建作业返回顶层 `id`。

### 13.7 通用状态码断言

`framework/assertions.py`：

```python
from requests import Response


def assert_status(
    response: Response,
    expected_status: int,
) -> None:
    assert response.status_code == expected_status, (
        f"请求：{response.request.method} {response.request.url}\n"
        f"期望状态码：{expected_status}\n"
        f"实际状态码：{response.status_code}\n"
        f"响应体：{response.text[:1000]}"
    )
```

这里不输出 `response.request.headers`，避免报告意外泄露 Authorization。

### 13.8 conftest.py 完整示例

`tests/conftest.py`：

```python
from collections.abc import Callable, Generator
from typing import Any

import pytest
from requests import Response

from framework.apis.assignment_api import AssignmentApi
from framework.apis.auth_api import AuthApi
from framework.assertions import assert_status
from framework.client import ApiClient
from framework.settings import Settings


@pytest.fixture(scope="session")
def settings() -> Settings:
    return Settings.from_env()


@pytest.fixture()
def anonymous_client(
    settings: Settings,
) -> Generator[ApiClient, None, None]:
    client = ApiClient(
        settings.base_url,
        timeout=settings.timeout,
        verify_tls=settings.verify_tls,
    )
    yield client
    client.close()


@pytest.fixture(scope="session")
def teacher_token(settings: Settings) -> str:
    with ApiClient(
        settings.base_url,
        timeout=settings.timeout,
        verify_tls=settings.verify_tls,
    ) as client:
        response = AuthApi(client).login(
            settings.teacher_username,
            settings.teacher_password,
        )
        assert_status(response, 200)

        token = response.json().get("access_token")
        assert isinstance(token, str) and token, (
            f"登录成功但没有有效 access_token：{response.text}"
        )
        return token


@pytest.fixture()
def teacher_client(
    settings: Settings,
    teacher_token: str,
) -> Generator[ApiClient, None, None]:
    client = ApiClient(
        settings.base_url,
        timeout=settings.timeout,
        verify_tls=settings.verify_tls,
    )
    client.set_bearer_token(teacher_token)
    yield client
    client.close()


@pytest.fixture(scope="session")
def student_token(settings: Settings) -> str:
    with ApiClient(
        settings.base_url,
        timeout=settings.timeout,
        verify_tls=settings.verify_tls,
    ) as client:
        response = AuthApi(client).login(
            settings.student_username,
            settings.student_password,
        )
        assert_status(response, 200)

        token = response.json().get("access_token")
        assert isinstance(token, str) and token, (
            f"学生登录成功但没有有效 access_token：{response.text}"
        )
        return token


@pytest.fixture()
def student_client(
    settings: Settings,
    student_token: str,
) -> Generator[ApiClient, None, None]:
    client = ApiClient(
        settings.base_url,
        timeout=settings.timeout,
        verify_tls=settings.verify_tls,
    )
    client.set_bearer_token(student_token)
    yield client
    client.close()


@pytest.fixture()
def assignment_api(
    teacher_client: ApiClient,
) -> AssignmentApi:
    return AssignmentApi(teacher_client)


@pytest.fixture()
def assignment_factory(
    assignment_api: AssignmentApi,
) -> Generator[
    Callable[[dict[str, Any]], Response],
    None,
    None,
]:
    created_ids: list[int] = []

    def create(payload: dict[str, Any]) -> Response:
        response = assignment_api.create(payload)
        assert_status(response, 201)

        assignment_id = response.json().get("id")
        assert isinstance(assignment_id, int), response.text
        created_ids.append(assignment_id)
        return response

    yield create

    cleanup_failures: list[str] = []
    for assignment_id in reversed(created_ids):
        response = assignment_api.delete(assignment_id)
        if response.status_code not in {204, 404}:
            cleanup_failures.append(
                f"id={assignment_id}, "
                f"status={response.status_code}, "
                f"body={response.text[:300]}"
            )

    assert not cleanup_failures, (
        "测试数据清理失败：\n" + "\n".join(cleanup_failures)
    )
```

设计要点：

- 配置只读一次；
- 教师 Token 会话内复用；
- 每条用例获得独立 Client，减少 Header/Cookie 污染；
- 工厂 fixture 可创建一条或多条作业；
- 只清理本用例记录的 ID；
- 若长时间运行会导致 Token 过期，应增加刷新或缩短 scope。

### 13.9 登录测试

`tests/auth/test_login.py`：

```python
import pytest

from framework.apis.auth_api import AuthApi
from framework.assertions import assert_status
from framework.client import ApiClient
from framework.settings import Settings


@pytest.mark.api
@pytest.mark.smoke
@pytest.mark.auth
def test_teacher_login_success(
    anonymous_client: ApiClient,
    settings: Settings,
) -> None:
    response = AuthApi(anonymous_client).login(
        settings.teacher_username,
        settings.teacher_password,
    )

    assert_status(response, 200)
    body = response.json()
    assert isinstance(body.get("access_token"), str)
    assert body["access_token"]


@pytest.mark.api
@pytest.mark.auth
@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        pytest.param(
            {"username": "", "password": "abc123"},
            422,
            id="empty-username",
        ),
        pytest.param(
            {"username": "teacher01", "password": ""},
            422,
            id="empty-password",
        ),
        pytest.param(
            {"username": "not-exist", "password": "wrong"},
            401,
            id="invalid-credential",
        ),
    ],
)
def test_login_invalid(
    anonymous_client: ApiClient,
    payload: dict[str, str],
    expected_status: int,
) -> None:
    response = anonymous_client.post(
        "/api/v1/auth/login",
        json=payload,
    )
    assert_status(response, expected_status)
    assert response.headers["Content-Type"].startswith(
        "application/json"
    )
```

### 13.10 发布作业测试

`tests/assignments/test_create_assignment.py`：

```python
from collections.abc import Callable
from uuid import uuid4

import pytest
from requests import Response


@pytest.mark.api
@pytest.mark.smoke
def test_teacher_can_create_assignment(
    assignment_factory: Callable[
        [dict[str, object]],
        Response,
    ],
) -> None:
    payload = {
        "title": f"接口自动化-{uuid4().hex[:8]}",
        "description": "pytest + Requests 创建",
        "class_ids": [1],
        "grading_rule_id": 1,
    }

    response = assignment_factory(payload)
    body = response.json()

    assert body["title"] == payload["title"]
    assert body["description"] == payload["description"]
    assert body["status"] == "published"
    assert isinstance(body["id"], int)
```

第一次接入真实项目时，先用 Postman 确认 endpoint、请求字段和响应结构，再替换模板。

---

## 14. 外部 JSON 数据驱动

数据很多且适合维护时，可外置非敏感 JSON。

`data/login_invalid_cases.json`：

```json
[
  {
    "id": "empty-username",
    "payload": {"username": "", "password": "abc123"},
    "expected_status": 422
  },
  {
    "id": "empty-password",
    "payload": {"username": "teacher01", "password": ""},
    "expected_status": 422
  },
  {
    "id": "invalid-credential",
    "payload": {"username": "not-exist", "password": "wrong"},
    "expected_status": 401
  }
]
```

```python
import json
from pathlib import Path
from typing import Any

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def load_json_cases(filename: str) -> list[dict[str, Any]]:
    path = PROJECT_ROOT / "data" / filename
    with path.open(encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError(f"{filename} 顶层必须是数组")
    return data


LOGIN_CASES = load_json_cases("login_invalid_cases.json")


@pytest.mark.parametrize(
    "case",
    LOGIN_CASES,
    ids=lambda case: case["id"],
)
def test_login_invalid_from_json(anonymous_client, case):
    response = anonymous_client.post(
        "/api/v1/auth/login",
        json=case["payload"],
    )
    assert response.status_code == case["expected_status"], (
        response.text
    )
```

选择建议：

- 数据少且与代码强相关：`pytest.param`；
- 数据多、结构化、无敏感内容：JSON；
- 简单二维表：CSV；
- 不要为了“分离”把所有用例都外置；
- 账号密码仍从环境变量读取。

---

## 15. 文件上传与下载

### 15.1 单文件上传

```python
from pathlib import Path


def test_upload_submission(student_client, tmp_path: Path):
    file_path = tmp_path / "answer.txt"
    file_path.write_text(
        "这是接口自动化生成的测试答案。",
        encoding="utf-8",
    )

    with file_path.open("rb") as file:
        response = student_client.post(
            "/api/v1/submissions",
            data={"assignment_id": "1001"},
            files={
                "file": (
                    file_path.name,
                    file,
                    "text/plain",
                )
            },
        )

    assert response.status_code == 201, response.text
    assert response.json()["filename"] == file_path.name
```

注意：

- 二进制模式 `rb`；
- 用 `with` 关闭文件；
- `tmp_path` 是 pytest 内置 fixture；
- 用 `files=` 时不要手动写 multipart Content-Type，Requests 会生成 boundary；
- 对大小、后缀、MIME 类型写正常与异常用例。

### 15.2 多文件

```python
with file_a.open("rb") as first, file_b.open("rb") as second:
    files = [
        ("files", ("a.txt", first, "text/plain")),
        ("files", ("b.txt", second, "text/plain")),
    ]
    response = student_client.post(
        "/api/v1/submissions/attachments",
        files=files,
    )
```

### 15.3 下载

```python
response = teacher_client.get(
    "/api/v1/attachments/2001/download"
)

assert response.status_code == 200, response.text
assert response.headers["Content-Type"] == "application/pdf"
assert len(response.content) > 0
```

可按契约检查 `Content-Disposition`；二进制文件不要当 JSON 解析。

---

## 16. JSON Schema 校验

`schemas/assignment_detail_schema.py`：

```python
ASSIGNMENT_DETAIL_SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "required": ["id", "title", "status", "created_at"],
    "properties": {
        "id": {"type": "integer"},
        "title": {"type": "string", "minLength": 1},
        "status": {
            "type": "string",
            "enum": ["draft", "published", "closed"],
        },
        "created_at": {
            "type": "string",
            "format": "date-time",
        },
        "attachments": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["id", "filename"],
                "properties": {
                    "id": {"type": "integer"},
                    "filename": {"type": "string"},
                },
            },
        },
    },
    "additionalProperties": True,
}
```

```python
from jsonschema import Draft202012Validator, FormatChecker

from schemas.assignment_detail_schema import (
    ASSIGNMENT_DETAIL_SCHEMA,
)


def assert_json_schema(data, schema):
    validator = Draft202012Validator(
        schema,
        format_checker=FormatChecker(),
    )
    errors = sorted(
        validator.iter_errors(data),
        key=lambda error: list(error.path),
    )
    assert not errors, "\n".join(
        f"path={list(error.path)}: {error.message}"
        for error in errors
    )


def test_assignment_detail_schema(teacher_client):
    response = teacher_client.get(
        "/api/v1/assignments/1001"
    )
    assert response.status_code == 200, response.text
    assert_json_schema(
        response.json(),
        ASSIGNMENT_DETAIL_SCHEMA,
    )
```

Schema 验证结构、类型、格式，不能代替业务断言。标题是否等于创建时提交的标题，仍需普通 `assert`。

`additionalProperties=False` 要谨慎，否则服务端新增兼容字段也会让测试失败。只有契约明确禁止额外字段时才关闭。

---

## 17. AI 批改异步任务：轮询而不是固定 sleep

常见流程：提交后返回 202 和 `task_id`，后台状态经过 `queued/running/completed/failed`。

固定 `time.sleep(30)` 会造成无效等待，也无法适应任务时长。推荐有截止时间的轮询：

```python
import time
from typing import Any

import pytest

from framework.client import ApiClient


def wait_for_grading_result(
    client: ApiClient,
    task_id: str,
    *,
    timeout: float = 90,
    interval: float = 1,
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    last_body: dict[str, Any] | None = None

    while time.monotonic() < deadline:
        response = client.get(
            f"/api/v1/grading/tasks/{task_id}"
        )
        assert response.status_code == 200, response.text

        body = response.json()
        last_body = body
        status = body["status"]

        if status == "completed":
            return body

        if status == "failed":
            pytest.fail(f"批改任务失败：{body}")

        assert status in {"queued", "running"}, body
        time.sleep(interval)

    pytest.fail(
        f"批改任务在 {timeout} 秒内未完成，"
        f"最后状态：{last_body}"
    )
```

```python
def test_submission_can_be_graded(student_client):
    response = student_client.post(
        "/api/v1/submissions/1001/grade"
    )
    assert response.status_code == 202, response.text

    task_id = response.json()["task_id"]
    result = wait_for_grading_result(
        student_client,
        task_id,
    )

    assert result["status"] == "completed"
    assert isinstance(result["score"], (int, float))
    assert 0 <= result["score"] <= 100
```

你的系统有“规范化→主批改→复核→可选结构化→确定性决策→失败转人工”。黑盒测试可验证：

- 正常任务最终完成并返回结构化结果；
- 节点失败时转人工，而不是记录消失；
- 状态只按允许路径变化；
- 同一 task_id 多次查询稳定；
- 超时返回明确状态；
- 用户只能查询自己有权查看的任务。

测试环境最好提供故障注入或测试桩，不要靠随机断网制造节点失败。

---

## 18. 数据清理、稳定性与并行

### 18.1 数据清理原则

- 只清理自己创建并记录 ID 的数据；
- 优先通过公开 API 清理；
- 不要写“测试结束删除所有作业”；
- 避免依赖固定 ID，先创建再查询；
- 不用排序插件掩盖测试依赖。

### 18.2 自动重试要谨慎

重试可能掩盖缺陷，尤其不能随便重试 POST 创建、提交等非幂等请求，否则可能重复数据。

只在以下条件下考虑：

- GET/HEAD 等明确幂等请求；
- 接口支持幂等键；
- 仅针对明确的瞬时 502/503/504；
- 有最大次数、日志与团队约定。

“偶尔失败就重跑三次”不是稳定性方案，应先排查数据污染、环境不稳和竞态。

### 18.3 pytest-xdist

```powershell
python -m pytest -n auto
```

开启前确保：

- 无顺序依赖；
- 数据唯一；
- 不共享可变全局变量；
- 账号和资源允许并发；
- 只清理自己的数据；
- 环境能承受并发。

pytest-xdist 使用多个进程，`session` fixture 是每个 worker 一份，并非所有 worker 共享同一 Python 对象。

串并行分开：

```powershell
python -m pytest -m "not serial" -n auto
python -m pytest -m serial
```

先保证串行连续跑 3～5 次稳定，再开启并行。

---

## 19. 测试报告

### 19.1 终端报告

```powershell
python -m pytest -ra -v
```

`-ra` 会显示失败、跳过、xfail 等额外摘要。

### 19.2 JUnit XML

```powershell
python -m pytest --junit-xml=reports/junit.xml
```

Jenkins、GitHub Actions 等 CI 可以读取这种格式。

### 19.3 pytest-html

```powershell
python -m pytest --html=reports/report.html --self-contained-html
```

报告可能包含 URL、参数和错误响应，因此：

- 不打印密码、Token；
- 报告不要公开上传；
- CI Artifact 设置合理保留时间；
- 失败时保留必要上下文，但隐藏敏感 Header。

### 19.4 为什么黑盒接口测试不强调 pytest-cov

`pytest-cov` 统计当前 Python 进程执行过的代码。若 Requests 请求的是独立运行的 FastAPI 服务，它通常只能统计测试框架代码，不能直接代表后端服务覆盖率。

服务端覆盖率应在被测应用进程中插桩或运行后端内部测试。不要把“测试脚本覆盖率高”误认为后端业务覆盖率高。

---

## 20. GitHub Actions 持续集成（2026 示例）

创建 `.github/workflows/api-tests.yml`：

```yaml
name: API tests

on:
  workflow_dispatch:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  api-tests:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout
        uses: actions/checkout@v7

      - name: Set up Python
        uses: actions/setup-python@v7
        with:
          python-version: "3.13"
          cache: "pip"

      - name: Install dependencies
        run: |
          python -m pip install --upgrade pip
          python -m pip install -r requirements.txt
          python -m pip check

      - name: Run API tests
        env:
          BASE_URL: ${{ secrets.TEST_BASE_URL }}
          TEACHER_USERNAME: ${{ secrets.TEST_TEACHER_USERNAME }}
          TEACHER_PASSWORD: ${{ secrets.TEST_TEACHER_PASSWORD }}
          STUDENT_USERNAME: ${{ secrets.TEST_STUDENT_USERNAME }}
          STUDENT_PASSWORD: ${{ secrets.TEST_STUDENT_PASSWORD }}
          VERIFY_TLS: "true"
        run: |
          mkdir -p reports
          python -m pytest -m "smoke" --junit-xml=reports/junit.xml --html=reports/report.html --self-contained-html

      - name: Upload reports
        if: always()
        uses: actions/upload-artifact@v7
        with:
          name: api-test-reports
          path: reports/
          if-no-files-found: error
          retention-days: 7
```

注意：

1. GitHub 托管 Runner 无法访问你电脑的 `127.0.0.1`；
2. 被测环境必须能被 Runner 访问，或使用自托管 Runner；
3. 测试账号放 GitHub Secrets，不写进 YAML；
4. 不要让新增、修改、删除数据的测试误连生产环境；
5. 外部 Fork 的 PR 默认不能直接读取仓库 Secrets，这是安全保护；
6. CI 可先跑 smoke，定时或发布前再跑 regression。

---

## 21. 常见报错与排查

### 21.1 401 Unauthorized

检查：

- 登录是否成功；
- Token 字段名；
- 是否为 `Bearer <token>`；
- Token 是否过期；
- 重定向是否影响认证；
- 是否加载了错误环境账号。

### 21.2 403 Forbidden

通常是身份已识别但无权限：

- 教师、学生、管理员 Token 是否混用；
- 资源是否属于其他课程或用户；
- 权限用例预期是否正确。

### 21.3 400 与 422

- 400：请求整体按业务规则无效；
- 422：请求可解析，但字段校验失败，FastAPI 常见；
- 最终以项目契约为准。

### 21.4 404

检查 Base URL、版本前缀、Path 参数、资源是否被删除、是否使用固定旧 ID，以及系统是否为了隐藏资源存在性而对无权限用户返回 404。

### 21.5 409

常见于重复用户名、重复提交、资源状态冲突、乐观锁冲突。

### 21.6 415

检查 `json=`、`data=`、`files=` 是否符合 Content-Type。上传文件时不要自己拼 multipart boundary。

### 21.7 JSONDecodeError

先看：

```python
print(response.status_code)
print(response.headers.get("Content-Type"))
print(response.text[:1000])
```

常见原因：204 无 Body、网关返回 HTML、接口返回纯文本、后端异常格式与文档不一致。

### 21.8 SSL 错误

正确顺序：

1. 检查系统时间；
2. 更新证书依赖；
3. 获取测试环境 CA；
4. 设置 `REQUESTS_CA_BUNDLE` 或 `verify=CA路径`；
5. 不长期使用 `verify=False`。

### 21.9 Connection refused

检查服务、IP/端口、Docker 端口映射、防火墙、CI 网络。`localhost` 指运行测试的机器，不一定是你的开发电脑。

### 21.10 pytest 未收集用例

检查文件 `test_*.py`、函数 `test_*`、类 `Test*`、是否错误定义 `__init__`，然后执行：

```powershell
python -m pytest --collect-only -q
```

### 21.11 ModuleNotFoundError

检查：

- 是否从项目根目录执行；
- 虚拟环境是否正确；
- 是否用 `python -m pytest`；
- 包目录是否需要 `__init__.py`；
- `importlib` 模式下项目模块能否正常导入；
- 不要在测试代码里随意修改 `sys.path`。

### 21.12 单独通过，整套失败

优先排查：

- 全局变量；
- 共用固定数据；
- Session Header 被其他用例修改；
- 清理误删；
- 顺序依赖；
- Token/资源生命周期；
- 并发冲突。

---

## 22. 初学者常见错误

### 错误 1：URL、账号、Token 全写死

改进：URL 与账号放环境变量，Token 由 fixture 登录获取。

### 错误 2：每条测试复制登录

改进：登录封装为 `AuthApi`，Token 由 fixture 管理。

### 错误 3：所有接口只断言 200

改进：按契约检查 200/201/204/400/401/403/404/409/422。

### 错误 4：不写 timeout

改进：Client 统一设置连接与读取超时。

### 错误 5：只校验状态码

改进：校验结构、业务字段与副作用。

### 错误 6：过度封装

改进：传输逻辑放 Client，路径放 API 类，业务断言留在测试。

### 错误 7：固定 sleep 等异步任务

改进：用带截止时间、成功/失败状态判断的轮询。

### 错误 8：共享全局 ID

改进：fixture 动态创建并清理。

### 错误 9：失败就重跑三次

改进：定位不稳定来源；非幂等 POST 不能随意重试。

### 错误 10：用 pytest + Requests 压测

它主要用于功能和回归测试。高并发、吞吐量和持续负载应使用 Locust、k6、JMeter 等专用工具。

### 错误 11：为了接口测试 mock 被测接口

验证真实后端时应访问测试环境。Mock 适合测试“客户端如何处理外部服务响应”，不能替代真实接口集成测试。

---

## 23. 与 Selenium 项目结合

你正在做教师端“发布作业”UI 自动化。接口自动化可用于准备前置数据：

- API 创建教师、班级、评分规则；
- Selenium 只验证页面交互；
- 测试结束用 API 删除作业；
- UI 用例不必每次从建班级开始点。

| 测试层 | 主要验证 |
| --- | --- |
| 单元测试 | 函数、类、业务规则 |
| 接口测试 | HTTP 契约、鉴权、业务流程、数据一致性 |
| UI 自动化 | 页面交互、元素、关键端到端流程 |

大部分业务组合放接口层，UI 保留少量核心流程，会更快、更稳定。

---

## 24. AI 智能作业批改系统实战清单

### 第一组：基础与登录

- [ ] 健康检查 200；
- [ ] 教师正确登录；
- [ ] 学生正确登录；
- [ ] 错误密码 401；
- [ ] 缺必填字段返回契约状态；
- [ ] 无 Token 访问受保护接口 401。

### 第二组：教师发布作业

- [ ] 合法数据发布；
- [ ] 缺少标题；
- [ ] 标题最大长度边界；
- [ ] 标题超长；
- [ ] 不存在班级 ID；
- [ ] 不存在评分规则 ID；
- [ ] 学生发布 403；
- [ ] 创建后详情一致；
- [ ] 删除后查询 404。

### 第三组：学生提交

- [ ] 合法文件；
- [ ] 不允许的类型；
- [ ] 空文件；
- [ ] 超过大小限制；
- [ ] 不存在的作业；
- [ ] 已关闭作业；
- [ ] 不能查看他人提交。

### 第四组：AI 批改

- [ ] 提交后返回 task_id；
- [ ] queued/running 最终进入 completed；
- [ ] 分数类型和范围正确；
- [ ] 反馈字段存在；
- [ ] 复核或结构化失败按设计转人工；
- [ ] failed 含可追踪错误信息；
- [ ] 同一任务重复查询稳定；
- [ ] 无权限用户不能查询。

### 第五组：查重与统计

- [ ] 查重结果范围正确；
- [ ] 相同与不同文档结果符合预期；
- [ ] 教师只能看所属课程统计；
- [ ] 空数据结构正确；
- [ ] 分页、排序、筛选符合契约。

优先顺序：

1. 登录→发布→提交主链路；
2. 401/403/404/422；
3. 边界、文件、异步状态；
4. 报告、CI、并行。

---

## 25. 7 天学习安排

### Day 1：Requests

- GET/POST；
- params、headers、json；
- 读取状态码和 JSON；
- 所有请求带 timeout。

练习：健康检查、登录成功、登录失败。

### Day 2：pytest

- 测试发现；
- 普通 assert；
- 按文件、函数、关键字执行；
- 阅读失败堆栈。

练习：把 Day 1 改成 5 条 pytest 用例。

### Day 3：fixture 与鉴权

- conftest；
- scope；
- fixture 获取 Token；
- yield 关闭 Session。

练习：匿名、教师、学生客户端。

### Day 4：参数化与用例设计

- pytest.param 与 id；
- 正常、异常、权限、边界；
- 简单 JSON 数据。

练习：登录至少 6 条，发布作业至少 6 条。

### Day 5：项目分层

- Settings；
- ApiClient；
- AuthApi、AssignmentApi；
- 消除重复 URL、登录、timeout。

### Day 6：高级场景

- 文件上传；
- JSON Schema；
- 异步轮询；
- 数据创建与清理。

练习：学生提交文件并等待批改。

### Day 7：报告、CI、复盘

- marker；
- HTML 与 JUnit；
- last-failed；
- CI 流程；
- 连续运行三次无数据残留。

练习：整理 10～20 条 smoke，一条命令执行并出报告。

---

## 26. 面试常问与参考回答

### 1. Postman 和 pytest + Requests 的区别？

Postman 适合调试、手工验证和快速搭建集合；pytest + Requests 更适合复用、复杂数据准备、批量回归、版本管理和 CI。实际工作先用 Postman 调通，再把长期回归场景写成 pytest。

### 2. pytest 在接口自动化中负责什么？

负责测试发现、断言、fixture、参数化、筛选、执行和报告；Requests 负责发送 HTTP 请求。

### 3. fixture 有什么作用？

统一准备与清理，例如读取配置、获取 Token、创建 Session、创建作业、结束后删除数据。scope 控制复用范围，yield 实现 teardown。

### 4. conftest.py 为什么不用 import？

pytest 会按测试目录层级自动发现 `conftest.py` 中的 fixture 与钩子。

### 5. `json=` 和 `data=` 的区别？

`json=` 序列化 Python 对象并设置 JSON Content-Type；`data=` 通常发送表单、字节或流。由接口契约决定。

### 6. 为什么使用 Session？

Session 复用连接，并保存 Cookie、默认 Header 和认证配置，减少重复代码和连接开销。

### 7. 为什么必须 timeout？

Requests 默认可能无限等待。连接与读取超时能防止环境异常卡住整套测试。

### 8. 401 与 403？

401 通常是未认证、Token 缺失或无效；403 是身份已识别但无权限。

### 9. 400 与 422？

400 表示请求无效；422 常用于请求可解析但字段校验不通过。FastAPI 默认常见 422，但最终以项目契约为准。

### 10. 只断言状态码够吗？

不够。还要按风险检查响应头、结构、业务字段和实际副作用。

### 11. 如何数据驱动？

数据少用 `@pytest.mark.parametrize`；数据多可读 JSON/CSV。账号、密码、Token 从环境变量读取。

### 12. 如何保证并行？

不依赖顺序，不共享可变全局变量，数据唯一，每条用例只清理自己的资源，账号和环境允许并发。

### 13. 如何测试异步批改？

获取 task_id 后带截止时间轮询；completed 返回，failed 立即失败，超时报告最后状态，不用固定 sleep。

### 14. 为什么不重试所有失败？

重试会掩盖缺陷，并可能重复非幂等 POST。仅对明确瞬时故障与幂等请求做有限、可观测的重试。

### 15. 如何接入 CI？

CI 设置固定 Python，安装锁定依赖，从 Secrets 注入环境配置，运行 pytest，生成 JUnit/HTML 并保存报告。写操作必须确认是测试环境。

### 16. 能做性能测试吗？

它适合功能与回归，不适合大量并发用户和持续负载；性能测试用 Locust、k6 或 JMeter。

### 17. 如何处理测试数据？

fixture 记录动态 ID，在 yield 后调用删除接口；数据加唯一后缀，不批量删除不属于本用例的资源。

### 18. 为什么使用 `--import-mode=importlib`？

它较少修改 `sys.path`，降低同名模块和误导入问题。项目模块要可正常导入，并从根目录运行。

---

## 27. 常用命令速查

```powershell
python -m pytest
python -m pytest -v
python -m pytest -m smoke
python -m pytest -m "not slow"
python -m pytest -k "assignment"
python -m pytest tests/auth/test_login.py::test_teacher_login_success
python -m pytest --last-failed
python -m pytest -x
python -m pytest --collect-only -q
python -m pytest --durations=10
python -m pytest --html=reports/report.html --self-contained-html
python -m pytest --junit-xml=reports/junit.xml
python -m pytest -n auto
python -m pytest --pdb
```

---

## 28. 学完后的合格标准

- [ ] 能从接口文档写正常、异常、边界、权限用例；
- [ ] 能解释 params、json、data、files；
- [ ] 所有请求有 timeout；
- [ ] 会 Session 与 Token；
- [ ] 会 function/session fixture；
- [ ] 会 conftest 与 yield 清理；
- [ ] 会参数化生成独立用例；
- [ ] 不依赖顺序和固定 ID；
- [ ] 会断言状态码、结构、业务字段、副作用；
- [ ] 会文件上传与异步任务；
- [ ] 会 marker 筛选 smoke/regression；
- [ ] 会生成 HTML/JUnit；
- [ ] 能说明本地与 CI 的区别；
- [ ] 整套运行后无垃圾数据。

可用于项目描述的表述：

> 使用 pytest + Requests 为 AI 智能作业批改系统编写接口自动化测试，覆盖登录鉴权、教师发布作业、学生提交、权限校验和异步批改状态；通过 fixture 管理 Token 与测试数据清理，使用参数化覆盖异常和边界场景，并生成 JUnit/HTML 报告接入持续集成。

只有确实完成这些内容、并能解释代码与取舍后，再这样写。

---

## 29. 官方资料

- [pytest 9.1.1（PyPI）](https://pypi.org/project/pytest/)
- [pytest 官方文档](https://docs.pytest.org/en/stable/)
- [pytest 9 配置与更新日志](https://docs.pytest.org/en/stable/changelog.html)
- [pytest 官方最佳实践](https://docs.pytest.org/en/stable/explanation/goodpractices.html)
- [pytest fixture](https://docs.pytest.org/en/stable/how-to/fixtures.html)
- [pytest 参数化](https://docs.pytest.org/en/stable/how-to/parametrize.html)
- [pytest 9 subtests](https://docs.pytest.org/en/stable/how-to/subtests.html)
- [pytest JUnit 输出](https://docs.pytest.org/en/stable/how-to/output.html)
- [Requests 2.34.2（PyPI）](https://pypi.org/project/requests/)
- [Requests 快速入门](https://requests.readthedocs.io/en/latest/user/quickstart/)
- [Requests 高级用法与 Session](https://requests.readthedocs.io/en/latest/user/advanced/)
- [Requests API 参考](https://requests.readthedocs.io/en/latest/api/)
- [python-dotenv（PyPI）](https://pypi.org/project/python-dotenv/)
- [jsonschema（PyPI）](https://pypi.org/project/jsonschema/)
- [pytest-html（PyPI）](https://pypi.org/project/pytest-html/)
- [pytest-xdist（PyPI）](https://pypi.org/project/pytest-xdist/)
- [GitHub Actions：构建和测试 Python](https://docs.github.com/zh/actions/tutorials/build-and-test-code/python)

---

## 最后的学习建议

不用把 Postman 扔掉。最实用的流程是：

1. Postman 看接口、调参数、确认响应；
2. 把值得长期回归的场景写成 pytest；
3. 先覆盖主流程，再补异常、权限、边界；
4. 每新增后端功能，同步新增接口测试；
5. 串行稳定后，再加报告、CI、并行。

第一周最重要的不是框架有多少层，而是能否写出可重复、可单独运行、不会污染环境的接口用例。
