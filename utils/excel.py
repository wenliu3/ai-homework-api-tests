import openpyxl

from config import EXCEL_PATH


def read_excel(sheet_name):
    """读取指定工作表的接口测试用例。"""

    # 打开Excel
    workbook = openpyxl.load_workbook(
        EXCEL_PATH,
        data_only=True,
    )

    # 选择工作表
    worksheet = workbook[sheet_name]

    # 第二行是英文key
    keys = [
        cell.value
        for cell in worksheet[2]
    ]

    data = []

    # 第三行开始是测试数据
    for row in worksheet.iter_rows(
        min_row=3,
        values_only=True,
    ):
        # 编号为空，说明这一行没有用例
        if row[0] is None:
            continue

        case = dict(zip(keys, row))

        # 只读取is_true为TRUE的用例
        if str(case["is_true"]).upper() == "TRUE":
            data.append(case)

    workbook.close()

    return data


if __name__ == "__main__":
    print(read_excel("Sheet1"))
