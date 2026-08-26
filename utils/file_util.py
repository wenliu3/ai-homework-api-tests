"""文件上传工具：把 Excel 中的文件路径配置转换为 requests 可用的 files 参数。

Excel 的"文件参数"列只保存文件路径信息，不写 open()。
配置是一个 dict，键名即 multipart 上传参数名（与 FastAPI 接口参数名一致），
值可以是单个路径或路径列表：

    单文件：{"files": "./data/files/作业要求.docx"}
    多文件：{"files": ["./data/files/要求.docx", "./data/files/模板.xlsx"]}
    文件夹：{"files": ["data/files/check"]}   # 无后缀视为文件夹，上传其中所有文件
    多参数：{"files": ["data/files/check"], "template_file": "data/files/实验模板.docx"}

发送时使用 multipart/form-data，普通字段放 data，不能再放 json：

    files = build_files(file_config)
    resp = session.post(url, data={"title": "..."}, files=files)
"""
import mimetypes
import os
from pathlib import Path

import config


def build_files(file_config, base_dir=None):
    """根据文件配置构建 multipart 文件上传参数。

    参数：
        file_config: dict，键为上传参数名（如 "files"、"template_file"），
            值为文件路径或路径列表，例如：
            {"files": ["data/files/check"], "template_file": "data/files/实验模板.docx"}
        base_dir: 相对路径的基准目录，默认取项目根目录 config.BASE_DIR

    路径规则：
        - 带文件后缀（如 .docx、.xlsx）：按单文件处理
        - 无后缀：视为文件夹，递归上传该文件夹下的所有文件

    返回：
        requests 的 files 参数列表，例如：
        [("files", ("作业要求.docx", <文件对象>, "application/octet-stream")),
         ("template_file", ("实验模板.docx", <文件对象>, "application/octet-stream"))]

    文件/文件夹不存在时抛出 FileNotFoundError，方便定位 Excel 用例填写的路径错误。
    """
    if base_dir is None:
        base_dir = config.BASE_DIR

    if not isinstance(file_config, dict):
        raise ValueError(f"文件配置必须是 dict，实际为：{file_config!r}")

    request_files = []

    for field_name, value in file_config.items():
        # 值可以是单个路径字符串，也可以是路径列表
        if isinstance(value, (str, os.PathLike)):
            paths = [value]
        elif isinstance(value, (list, tuple)):
            paths = value
        else:
            raise ValueError(
                f"字段 {field_name} 的配置必须是文件路径或路径列表，"
                f"实际为：{value!r}"
            )

        for file_path in paths:
            path = Path(file_path)

            # 支持相对项目根目录的路径，如 "./data/files/作业要求.docx"
            if not path.is_absolute():
                path = base_dir / path

            # 无后缀的路径视为文件夹：递归取出其中所有文件
            if not path.suffix:
                if not path.is_dir():
                    raise FileNotFoundError(f"上传文件夹不存在：{path}")
                candidate_paths = sorted(
                    p for p in path.rglob("*") if p.is_file()
                )
            else:
                if not path.is_file():
                    raise FileNotFoundError(f"上传文件不存在：{path}")
                candidate_paths = [path]

            for p in candidate_paths:
                mime_type = (
                    mimetypes.guess_type(p.name)[0]
                    or "application/octet-stream"
                )

                request_files.append(
                    (
                        field_name,  # 键名即后端接收文件的参数名，与 FastAPI 接口一致
                        (
                            p.name,
                            p.open("rb"),
                            mime_type,
                        ),
                    )
                )

    return request_files
