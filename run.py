import shutil
import subprocess
import sys
from pathlib import Path

import pytest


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


def main():
    # 运行pytest
    exit_code = pytest.main()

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

    sys.exit(exit_code)


if __name__ == "__main__":
    main()