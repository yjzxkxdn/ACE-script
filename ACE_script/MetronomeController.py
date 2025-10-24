from ACE_script.mcp_client import _get_client


class MetronomeController:
    """节拍器控制：启用/禁用节拍器。"""

    @classmethod
    def is_on(cls) -> bool:
        """检查节拍器是否启用"""
        return _get_client().call_tool("get_metronome_on", {})

    @classmethod
    def set_on(cls, enabled: bool) -> None:
        """启用或禁用节拍器"""
        _get_client().call_tool("set_metronome_on", {"isMetronomeOn": enabled})

    @classmethod
    def toggle(cls) -> None:
        """切换节拍器开关状态"""
        cls.set_on(not cls.is_on())