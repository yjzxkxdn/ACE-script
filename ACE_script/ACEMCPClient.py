import requests
from typing import List, Dict, Any, Optional, Tuple

class ACEMCPClient:
    def __init__(self, base_url: str = "http://127.0.0.1:21572/mcp"):
        self.base_url = base_url
        self.request_id = 0
        self.initialized = False
        
    def _get_next_id(self) -> int:
        """获取下一个请求ID"""
        self.request_id += 1
        return self.request_id
    
    def _send_request(self, method: str, params: Dict = None) -> Optional[Dict]:
        """发送JSON-RPC请求"""
        if params is None:
            params = {}
            
        payload = {
            "jsonrpc": "2.0",
            "id": self._get_next_id(),
            "method": method,
            "params": params
        }
        
        try:
            response = requests.post(
                self.base_url, 
                json=payload,
                timeout=10
            )
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.ConnectionError:
            print("❌ 无法连接到ACE Studio MCP服务")
        except requests.exceptions.Timeout:
            print("❌ 请求超时")
        except Exception as e:
            print(f"❌ 请求错误: {e}")
            
        return None
    
    def initialize(self) -> bool:
        """初始化MCP会话"""
        params = {
            "protocolVersion": "2024-11-05",
            "capabilities": {
                "roots": {"listChanged": True},
                "sampling": {}
            },
            "clientInfo": {
                "name": "badapple-player",
                "version": "1.0.0"
            }
        }
        
        result = self._send_request("initialize", params)
        if result and "result" in result:
            self.initialized = True
            print("✅ MCP会话初始化成功")
            return True
        else:
            error = result.get("error", {}) if result else {"message": "Unknown error"}
            print(f"❌ 初始化失败: {error.get('message')}")
            return False
    
    def list_tools(self) -> List[Dict]:
        """获取可用的工具列表"""
        if not self.initialized:
            print("❌ 请先初始化MCP会话")
            return []
            
        result = self._send_request("tools/list")
        if result and "result" in result:
            tools = result["result"].get("tools", [])
            print(f"🎵 发现 {len(tools)} 个可用工具:")
            
            # 提取工具名称并用引号包裹
            tool_names = [f'"{tool.get("name")}"' for tool in tools]
            
            # 不换行输出，用逗号分隔
            print(", ".join(tool_names))
            
            return tools
        
        print("❌ 无法获取工具列表")
        return []
    
    def call_tool(self, tool_name: str, arguments: Dict = None) -> Any:
        """调用指定的工具"""
        print("调用了",tool_name)
        if not self.initialized:
            print("❌ 请先初始化MCP会话")
            return None
            
        if arguments is None:
            arguments = {}
            
        params = {
            "name": tool_name,
            "arguments": arguments
        }
        
        result = self._send_request("tools/call", params)
        if result and "result" in result:
            return result["result"]
        else:
            error = result.get("error", {}) if result else {"message": "Unknown error"}
            print(f"❌ 调用工具 {tool_name} 失败: {error.get('message')}")
            return None



if __name__ == "__main__":
    pass