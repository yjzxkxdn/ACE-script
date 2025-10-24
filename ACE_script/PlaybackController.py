from typing import Literal, NamedTuple, Optional
from enum import Enum
from dataclasses import dataclass
from ACE_script.mcp_client import _get_client

class PlaybackState(NamedTuple):
    status: Literal["stopped", "playing", "playing but interrupted"]
    position_seconds: float

@dataclass
class LoopRange:
    start_tick: int
    end_tick: int
    is_valid: bool
    is_active: bool

    def __post_init__(self):
        if self.start_tick < 0 or self.end_tick <= self.start_tick:
            raise ValueError("Invalid loop range: start must be >=0 and < end")

    @property
    def length_ticks(self) -> int:
        return self.end_tick - self.start_tick

    def __str__(self) -> str:
        status = "ACTIVE" if self.is_active else "INACTIVE"
        valid = "VALID" if self.is_valid else "INVALID"
        return f"Loop [{self.start_tick}–{self.end_tick}) | {status} | {valid}"


@dataclass
class MarkerLine:
    tick: int
    scope: str  # 'global', 'arrangement', 'editor'
    track_index: Optional[int] = None

    def __post_init__(self):
        if self.tick < 0:
            raise ValueError("Marker line tick must be non-negative")
        if self.scope not in ('global', 'arrangement', 'editor'):
            raise ValueError("Invalid scope")

class MarkerLineFocusArea(Enum):
    ARRANGEMENT = "arrangement"      # 编排视图（轨道区）
    PIANO_ROLL = "pianoRoll"         # 钢琴卷帘（Sing/Instrument 编辑器）
    MIXER = "mixer"                  # 混音台
    CHORD_TRACK = "chordTrack"
    OTHER = "other"

class PlaybackController:
    """统一控制播放、合成状态的高层接口。"""

    @classmethod
    def get_status(cls) -> PlaybackState:
        """获取当前播放状态与播放头位置（秒）。"""
        raw_data = _get_client().call_tool("get_playback_status", {})
        raw = raw_data["structuredContent"]
        return PlaybackState(
            status=raw["status"],
            position_seconds=raw["position"]
        )

    @classmethod
    def start(cls) -> None:
        """开始播放（若内容未合成，将进入 'playing but interrupted' 状态）。"""
        _get_client().call_tool("control_playback", {"action": "start"})

    @classmethod
    def stop(cls) -> None:
        """停止播放并清除播放意图。"""
        _get_client().call_tool("control_playback", {"action": "stop"})

    @classmethod
    def toggle(cls) -> None:
        """根据当前意图切换播放/停止状态。"""
        _get_client().call_tool("control_playback", {"action": "toggle"})

    @classmethod
    def is_playing(cls) -> bool:
        """判断用户是否有播放意图（即状态为 playing 或 playing but interrupted）。"""
        return cls.get_status().status in ("playing", "playing but interrupted")

    @classmethod
    def is_stopped(cls) -> bool:
        """判断是否已完全停止。"""
        return cls.get_status().status == "stopped"

    @classmethod
    def get_position(cls) -> float:
        """获取当前播放头位置（秒）。"""
        return cls.get_status().position_seconds

    # ———————— 循环区域 ————————

    @classmethod
    def get_loop_range(cls) -> LoopRange:
        """获取当前循环范围信息。"""
        info = _get_client().call_tool("get_loop_info", {})
        info = info["structuredContent"]
        return LoopRange(
            start_tick=info["start"],
            end_tick=info["end"],
            is_valid=info["isValid"],
            is_active=info["isActive"]
        )

    @classmethod
    def set_loop_range(cls, start_tick: int, end_tick: int, activate: bool = False) -> None:
        """设置循环范围（ticks），可选激活循环。"""
        if start_tick >= end_tick:
            raise ValueError("start_tick must be < end_tick")
        _get_client().call_tool("set_loop_range", {"start": start_tick, "end": end_tick})
        if activate:
            cls.set_loop_active(True)

    @classmethod
    def set_loop_active(cls, active: bool) -> None:
        """激活或停用循环播放。"""
        _get_client().call_tool("set_loop_active", {"isActive": active})

    # ———————— 标记线（光标） ————————

    @classmethod
    def get_marker_line(cls, scope: str = "global") -> MarkerLine:
        """获取当前标记线位置。"""
        pos = _get_client().call_tool("get_marker_line_position", {"scope": scope})
        pos = pos["structuredContent"]
        return MarkerLine(
            tick=pos["tick"],
            scope=scope,
            track_index=pos.get("trackIndex")
        )

    @classmethod
    def set_marker_line(
        cls,
        tick: int,
        scope: str = "global",
        track_index: Optional[int] = None,
        force_seek: bool = False
    ) -> None:
        """设置标记线位置（支持播放中跳转）。"""
        if scope not in {"global", "arrangement", "editor"}:
            raise ValueError("scope 必须是 'global', 'arrangement' 或 'editor'")
        params = {
            "tick": tick,
            "scope": scope,
            "forceSeek": force_seek,
            "is_global_tick": True
        }
        if track_index is not None:
            params["trackIndex"] = track_index
        _get_client().call_tool("change_marker_line_position", params)
        
    @classmethod
    def get_marker_line_focus_area(cls) -> "MarkerLineFocusArea":
        raw = _get_client().call_tool("get_marker_line_focus", {})
        print(raw)
        area_str = raw["structuredContent"]["focus"]
        try:
            area = MarkerLineFocusArea(area_str)
        except ValueError:
            area = MarkerLineFocusArea.OTHER
        return area

    @classmethod
    def seek_to_time(cls, seconds: float) -> None:
        """跳转到指定时间（秒），强制跳转（即使在播放中）。"""
        if seconds < 0:
            raise ValueError("时间不能为负数")
        _get_client().call_tool("seek_marker_line_position", {"time": seconds})

    # ———————— 合成状态 ————————

    @classmethod
    def is_synthesizing(cls) -> bool:
        """检查是否有内容正在合成中。"""
        response = _get_client().call_tool("get_synthesis_status", {})
        # 精确匹配已知的两种返回文本
        if 'content' in response and len(response['content']) > 0:
            text_content = response['content'][0]['text'].lower()
            if "no content synthesis" in text_content:
                return False
            if "content synthesis is currently in progress" in text_content:
                return True
        return False

    @classmethod
    def wait_for_synthesis(cls, timeout_seconds: float = 30.0) -> bool:
        """
        （可选扩展）轮询等待合成完成。
        返回 True 表示合成已完成，False 表示超时。
        """
        import time
        start = time.time()
        while cls.is_synthesizing():
            if time.time() - start > timeout_seconds:
                return False
            time.sleep(0.1)
        return True
    
if __name__ == "__main__":
    print("===== 播放控制器全面测试 =====")
    
    # 测试1：基本播放控制
    print("\n测试1：基本播放控制")
    print("初始状态:", PlaybackController.get_status())
    input("请确认初始状态，按Enter继续...")
    
    # 测试2：启动播放
    print("\n测试2：启动播放")
    PlaybackController.start()
    current_state = PlaybackController.get_status()
    print("当前状态:", current_state)
    assert current_state.status in ("playing", "playing but interrupted")
    input("请确认状态变为playing/playing but interrupted，按Enter继续...")
    
    # 测试3：切换播放状态
    print("\n测试3：切换播放状态")
    PlaybackController.toggle()
    print("切换后状态:", PlaybackController.get_status())
    assert PlaybackController.is_stopped()
    input("请确认播放已停止，按Enter继续...")
    
    # 测试4：循环区域控制
    print("\n测试4：循环区域控制")

    # 设置循环区域
    print("设置循环区域(ticks: 1000-5000)")
    PlaybackController.set_loop_range(1000, 5000, activate=True)
    loop_info = PlaybackController.get_loop_range()
    print("当前循环:", loop_info)
    assert loop_info.is_active and loop_info.is_valid
    assert loop_info.length_ticks == 4000
    
    # 测试循环激活/停用
    print("停用循环")
    PlaybackController.set_loop_active(False)
    loop_info = PlaybackController.get_loop_range()
    print("当前循环:", loop_info)
    assert not loop_info.is_active
        
    input("请确认循环功能正常，按Enter继续...")
    
    # 测试5：标记线控制
    print("\n测试5：标记线控制")

    # 获取当前标记线
    marker = PlaybackController.get_marker_line()
    print("当前全局标记线:", marker)
    marker_line_focus_area = PlaybackController.get_marker_line_focus_area()
    print("当前标记线焦点区域:", marker_line_focus_area)
    
    # 设置新位置
    new_pos = 2000
    print(f"设置标记线到ticks: {new_pos}")
    PlaybackController.set_marker_line(new_pos)
    marker = PlaybackController.get_marker_line()
    print("更新后标记线:", marker)
    assert marker.tick == new_pos
    
    # 测试时间跳转
    seek_time = 5.0
    print(f"跳转到时间(秒): {seek_time}")
    PlaybackController.seek_to_time(seek_time)
    print("当前播放头位置:", PlaybackController.get_position())
    assert abs(PlaybackController.get_position() - seek_time) < 0.1
        

    input("请确认标记线功能正常，按Enter继续...")
    
    # 测试6：播放头位置
    print("\n测试6：播放头位置")
    PlaybackController.start()
    pos = PlaybackController.get_position()
    print("播放头位置(秒):", pos)
    assert pos >= 0
    input("请确认位置数值合理(>0)，按Enter继续...")
    
    # 测试7：合成状态检查
    print("\n测试7：合成状态检查")
    synth_status = PlaybackController.is_synthesizing()
    print("正在合成:", synth_status)
    input("请根据实际合成状态确认，按Enter继续...")
    
    # 测试8：完整工作流
    print("\n测试8：完整工作流")
    print("1. 停止播放")
    PlaybackController.stop()
    print("2. 设置循环区域")
    PlaybackController.set_loop_range(0, 10000, activate=True)
    print("3. 设置标记线")
    PlaybackController.set_marker_line(0)
    print("4. 开始播放")
    PlaybackController.start()
    
    print("\n当前完整状态:")
    print("播放状态:", PlaybackController.get_status())
    print("循环状态:", PlaybackController.get_loop_range())
    print("标记线位置:", PlaybackController.get_marker_line())
    print("合成状态:", PlaybackController.is_synthesizing())
    input("请确认所有状态正确，按Enter结束测试...")
    
    # 清理测试状态
    print("\n清理测试状态")
    PlaybackController.stop()
    PlaybackController.set_loop_active(False)
    print("最终状态:", PlaybackController.get_status())
    input("请确认已恢复初始状态，按Enter退出...")
    
    print("\n===== 所有测试完成 =====")