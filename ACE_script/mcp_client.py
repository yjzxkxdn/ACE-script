from typing import Optional
from ACE_script.ACEMCPClient import ACEMCPClient

_shared_client: Optional[ACEMCPClient] = None

def _get_client() -> ACEMCPClient:
    global _shared_client
    if _shared_client is None:
        _shared_client = ACEMCPClient()
        if not _shared_client.initialize():
            raise RuntimeError("无法初始化 ACE Studio MCP 客户端，请确保服务正在运行。")
    return _shared_client


def initialize_client(base_url: str = "http://127.0.0.1:21572/mcp") -> bool:
    global _shared_client
    _shared_client = ACEMCPClient(base_url=base_url)
    return _shared_client.initialize()