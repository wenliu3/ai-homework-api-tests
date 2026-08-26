class Context:
    """保存接口运行过程中提取的变量。"""

    def __init__(self):
        self.data = {}

    def set(self, name, value):
        self.data[name] = value

    def get(self, name):
        if name not in self.data:
            raise KeyError(
                f"变量不存在：{name}"
            )

        return self.data[name]

    def update(self, values):
        self.data.update(values)