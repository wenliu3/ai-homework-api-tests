import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

import config


BASE_DIR = Path(__file__).resolve().parent

ALLURE_RESULTS = (
    BASE_DIR
    / "reports"
    / "allure-results"
)

ALLURE_REPORT = (
    BASE_DIR
    / "reports"
    / "allure-report"
)


def _prepare_report_extras():
    """向 allure-results 写入环境、执行器信息，并携带上一次报告的 history。

    history 用于报告生成 Trend 趋势图与 Retries 历史；
    environment.properties / executor.json 对应 Overview 页的环境与执行器卡片。
    需在 pytest 运行结束后写入（--clean-alluredir 会清空结果目录）。
    """
    ALLURE_RESULTS.mkdir(parents=True, exist_ok=True)

    # 携带上一次报告的执行历史，生成趋势图
    previous_history = ALLURE_REPORT / "history"
    if previous_history.is_dir():
        shutil.copytree(previous_history, ALLURE_RESULTS / "history", dirs_exist_ok=True)

    # 环境信息（properties 按 Java 规范只写 ASCII，避免乱码）
    env_lines = [
        f"base_url={config.BASE_URL}",
        f"python={platform.python_version()}",
        f"platform={platform.system()} {platform.release()}",
        f"runner=pytest+allure",
    ]
    (ALLURE_RESULTS / "environment.properties").write_text(
        "\n".join(env_lines) + "\n", encoding="utf-8"
    )

    executor = {
        "name": "local-runner",
        "type": "pytest",
        "buildName": f"regression-{time.strftime('%Y%m%d-%H%M%S')}",
        "buildOrder": int(time.time()),
        "reportName": "AI智能作业批改系统-接口自动化测试报告",
    }
    (ALLURE_RESULTS / "executor.json").write_text(
        json.dumps(executor, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main():
    # 运行pytest
    exit_code = pytest.main()

    _prepare_report_extras()

    # 查找Allure命令行程序
    allure_command = shutil.which("allure")

    if allure_command is None:
        print(
            "pytest执行完成，但没有找到Allure命令。"
        )
        print(
            "请先运行 allure --version 检查。"
        )
        sys.exit(exit_code)

    # 确保reports目录存在
    ALLURE_REPORT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # 生成Allure HTML报告
    subprocess.run(
        [
            allure_command,
            "generate",
            str(ALLURE_RESULTS),
            "-o",
            str(ALLURE_REPORT),
            "--clean",
        ],
        check=False,
    )

    print(
        f"Allure报告已生成：{ALLURE_REPORT}"
    )
    print(
        '执行 allure open reports/allure-report 可查看带趋势图和环境的完整报告'
    )

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
