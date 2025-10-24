from typing import List, Optional, Dict, Any, Union
from dataclasses import dataclass, field
from ACE_script.mcp_client import _get_client

@dataclass
class ProjectInfo:
    name: str  # 空字符串表示未保存
    duration_ticks: int

@dataclass
class TrackBasicInfo:
    index: int
    type: str  # 'Sing', 'Instrument', 'GenericMidi', 'Audio'
    name: str
    sound_source_name: Optional[str] = None  # Audio 轨道为 None
    clip_count: int = 0

@dataclass
class ColorPalette:
    colors: List[str]  # 如 ['#EC4F44', '#3A86FF', ...]

@dataclass
class MeasurePosition:
    bar: int
    beat: Optional[int] = None  # 仅 consider_beat=True 时存在
    tick_offset: int = 0

class ACE:
    """
    ACE Studio 杂项工具集合：项目信息、坐标转换、轨道查询、编辑器控制等。
    """
    # 编辑器控制
    @staticmethod
    def open_editor():
        """请求打开并聚焦模式编辑器窗口"""
        _get_client().call_tool("ask_editor_to_open", {})

    
    # 项目信息
    @staticmethod
    def get_project_info() -> ProjectInfo:
        resp = _get_client().call_tool("get_project_status_info", {})
        return ProjectInfo(
            name=resp.get("projectName", ""),
            duration_ticks=resp.get("projectDuration", 0)
        )

    
    # 颜色系统
    @staticmethod
    def get_color_palette() -> ColorPalette:
        resp = _get_client().call_tool("get_color_palette", {})
        return ColorPalette(colors=resp.get("colors", []))

    
    # 时间与 Tick 转换
    @staticmethod
    def tick_to_seconds(tick: int) -> float:
        if tick < 0:
            raise ValueError("tick 必须 >= 0")
        resp = _get_client().call_tool("tick_to_time", {"tick": tick})
        return resp["time"]

    @staticmethod
    def seconds_to_tick(time: float) -> int:
        if time < 0:
            raise ValueError("time 必须 >= 0")
        resp = _get_client().call_tool("time_to_tick", {"time": time})
        return resp["tick"]

    
    # 小节/节拍与 Tick 转换
    @staticmethod
    def tick_to_measure(tick: int, consider_beat: bool = False) -> MeasurePosition:
        if tick < 0:
            raise ValueError("tick 必须 >= 0")
        resp = _get_client().call_tool("tick_to_measure_pos", {
            "tick": tick,
            "considerBeatMode": consider_beat
        })
        return MeasurePosition(
            bar=resp["barPos"],
            beat=resp.get("beatPos") if consider_beat else None,
            tick_offset=resp["tickOffset"]
        )

    @staticmethod
    def measure_to_tick(
        bar: int,
        tick_offset: int = 0,
        beat: Optional[int] = None
    ) -> int:
        if bar < 0 or tick_offset < 0:
            raise ValueError("bar 和 tick_offset 必须 >= 0")
        consider_beat = beat is not None
        params = {
            "barPos": bar,
            "tickOffset": tick_offset,
            "considerBeatMode": consider_beat
        }
        if consider_beat:
            if beat < 0:
                raise ValueError("beat 必须 >= 0")
            params["beatPos"] = beat
        resp = _get_client().call_tool("measure_pos_to_tick", params)
        return resp["tick"]


    # 全局 Tick 与编辑器 Tick 转换
    @staticmethod
    def editor_tick_to_global(editor_tick: int) -> int:
        resp = _get_client().call_tool("editor_tick_to_global_tick", {"editorTick": editor_tick})
        return resp["globalTick"]

    @staticmethod
    def global_tick_to_editor(global_tick: int) -> int:
        resp = _get_client().call_tool("global_tick_to_editor_tick", {"globalTick": global_tick})
        return resp["editorTick"]


    # 轨道信息
    @staticmethod
    def get_content_track_count() -> int:
        resp = _get_client().call_tool("get_content_track_count", {})
        return resp.get("trackCount", 0)

    @staticmethod
    def get_content_tracks() -> List[TrackBasicInfo]:
        resp = _get_client().call_tool("get_content_track_basic_info_list", {})
        tracks = []
        for t in resp.get("tracks", []):
            track = TrackBasicInfo(
                index=t["trackIndex"],
                type=t["trackType"],
                name=t["trackName"],
                clip_count=t.get("clipCount", 0)
            )
            # Audio 轨道没有 soundSourceName 字段
            if t["trackType"] != "Audio":
                track.sound_source_name = t.get("soundSourceName", "")
            tracks.append(track)
        return tracks

    @staticmethod
    def get_track_meta(track_index: int) -> Dict[str, Any]:
        """获取轨道完整元数据（混音器、音源、MIDI 输入等）"""
        resp = _get_client().call_tool("get_content_track_meta_settings", {"trackIndex": track_index})
        return resp  # 结构复杂，建议按需解析

    @staticmethod
    def get_singer_recipe(track_index: int, singer_index: int = 0) -> Dict[str, Any]:
        """获取歌唱轨道上某歌手的详细配方（仅 Sing 轨道有效）"""
        resp = _get_client().call_tool("get_sing_track_single_singer_recipe", {
            "trackIndex": track_index,
            "singerIndex": singer_index
        })
        return resp