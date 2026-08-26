"""SSL 工具：创建不加载系统证书的 SSL context。

放在独立模块中，避免 config 与 utils 之间循环导入。
"""
import ssl


def get_ssl_context():
    """创建不加载系统证书的 SSL context，避免 Windows 证书存储损坏导致 ASN1 报错。"""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    return ctx
