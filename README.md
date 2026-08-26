# requests_learn

基于 `pytest + requests + allure` 的接口自动化测试项目，用于对「AI 智能作业批改系统」后端接口做全量回归测试。

## 技术栈

- Python 3.8+
- pytest：测试框架
- requests：HTTP 请求
- allure-pytest：测试报告
- pymysql：数据库直连校验与数据清理
- openpyxl：Excel 测试用例读取
- jsonpath-ng：响应结果断言
- jinja2：请求参数模板渲染

## 目录结构

```
requests_learn/
├── config.py          # 全局配置（BaseURL、账号、数据库连接）
├── conftest.py        # pytest 全局 fixture（上下文、收尾清理）
├── pytest.ini         # pytest 配置（用例目录、Allure 输出、日志）
├── run.py             # 一键运行：执行测试并生成 Allure 报告
├── scripts/           # 测试用例脚本
│   └── test_requests.py
├── utils/             # 工具模块（请求封装、断言、Excel 读取等）
├── data/              # Excel 接口测试用例（数据驱动）
├── docs/              # 接口文档与学习文档
├── reports/           # Allure 报告输出（已 gitignore）
└── log/               # 运行日志（已 gitignore）
```

## 快速开始

1. 安装依赖：

   ```bash
   pip install -r requirements.txt
   ```

2. 准备测试数据：

   将接口测试用例放入 `data/my_interface.xlsx`（如项目内置的 `data/my_interface.xlsx`），并按需准备 `data/files/` 下的作业附件文件。

3. 修改配置：

   在 `config.py` 中按实际环境调整 `BASE_URL`、账号密码及 `DB_CONFIG`。

4. 运行测试并生成报告：

   ```bash
   python run.py
   ```

   或仅运行测试：

   ```bash
   pytest
   ```

## 测试用例格式（Excel 数据驱动）

用例保存在 `data/my_interface.xlsx` 中，每行一个用例，关键列：

- `id`：用例编号（可为数字或 `auth_1`、`class_2` 等自定义标识，用于依赖引用）
- `title`：用例标题
- `method`：请求方法
- `url`：接口路径
- `data` / `json` / `files`：请求参数（支持 Jinja2 模板语法，如 `{{admin_token}}`）
- `extract`：提取响应中的变量（如 `token`），供后续用例引用
- `validate`：断言规则

框架会自动按 `id` 建立用例依赖，先执行的用例提取出的变量可供后续用例使用。

## 数据清理

`conftest.py` 中的 session 级 fixture 会在所有用例结束后自动清理测试产生的用户关联数据，并执行 `teardown` 表的删除接口用例，保证可重复运行。

## 注意事项

- 项目为公开演示用途，`config.py` 中的数据库地址与账号密码为本地测试环境配置，请勿用于生产环境。
- `data/files/`（学生作业附件）涉及个人信息，不纳入版本控制。
