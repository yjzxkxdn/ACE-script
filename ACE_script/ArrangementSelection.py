from dataclasses import dataclass
from typing import Optional, Tuple
from ACE_script.mcp_client import _get_client

@dataclass
class ArrangementSelection:
    time_range: Tuple[int, int]      # (begin, end)，允许 begin == end（行选择）
    track_range: Tuple[int, int]     # (begin_track, end_track)

    @property
    def is_line_selection(self) -> bool:
        return self.time_range[0] == self.time_range[1]

    @property
    def time_position(self) -> int:
        """如果是行选择，返回该时间位置；否则返回起始时间"""
        return self.time_range[0]

    @classmethod
    def get_selection(cls) -> "ArrangementSelection":
        resp = _get_client().call_tool("get_current_arrangement_view_selection_range", {})
        # 优先使用structuredContent中的数据
        data = resp["structuredContent"]
        
        # 处理水平选择（时间范围）
        h = data["horizontalSelection"]
        time_range = (h["begin"], h["end"])
        
        # 处理垂直选择（轨道范围）
        v = data["verticalSelection"]
        track_range = (v["begin"], v["end"])
        
        return cls(time_range=time_range, track_range=track_range)

    def set_selection(self) -> None:
        # 现在 always valid，因为 time_range 永远是 (a, b)
        _get_client().call_tool("make_new_arrangement_view_selection_range", {
            "horizontalSelection": {
                "begin": self.time_range[0],
                "end": self.time_range[1],
            },
            "verticalSelection": {
                "begin": self.track_range[0],
                "end": self.track_range[1],
            }
        })
        
    def delete_content(self) -> None:
        """
        删除当前选择范围内的所有内容：
        完全或部分重叠的 Clip（会先分割，再删重叠部分）
        速度轨道（track index < 0）中的速度点
        拍号轨道（track index < 0）中的拍号变更
        """
        self.set_selection()
        _get_client().call_tool("delete_arrangement_view_selection", {})

    @classmethod
    def line_at(cls, tick: int, track_range: Tuple[int, int]) -> "ArrangementSelection":
        """创建一个在指定 tick 位置的行选择"""
        return cls(time_range=(tick, tick), track_range=track_range)

    @classmethod
    def range_from(cls, start_tick: int, end_tick: int, track_range: Tuple[int, int]) -> "ArrangementSelection":
        """创建一个时间范围选择（必须 start <= end）"""
        if start_tick > end_tick:
            raise ValueError("start_tick must be <= end_tick")
        return cls(time_range=(start_tick, end_tick), track_range=track_range)
    
    
if __name__ == "__main__":
    print("===== ArrangementSelection 测试 =====")
    
    # 测试1：创建基本选择
    print("\n测试1：创建基本选择")
    line_select = ArrangementSelection.line_at(1000, (0, 2))
    print(f"行选择: {line_select}")
    print(f"是否为行选择: {line_select.is_line_selection}")
    print(f"时间位置: {line_select.time_position}")
    line_select.set_selection()
    input("请确认行选择创建正确，按Enter继续...")
    
    range_select = ArrangementSelection.range_from(2000, 5000, (1, 3))
    print(f"\n范围选择: {range_select}")
    print(f"是否为行选择: {range_select.is_line_selection}")
    print(f"起始时间: {range_select.time_position}")
    range_select.set_selection()
    input("请确认范围选择创建正确，按Enter继续...")

    # 测试2：获取当前选择
    print("\n测试2：获取当前选择")
    try:
        current_select = ArrangementSelection.get_selection()
        print(f"当前选择: {current_select}")
        print(f"时间范围: {current_select.time_range}")
        print(f"轨道范围: {current_select.track_range}")
    except Exception as e:
        print(f"获取选择失败: {e}")
    input("请确认当前选择读取正确，按Enter继续...")


    # 测试3：删除内容
    print("\n测试3：删除选择内容")
    try:
        # 先创建一个安全范围的删除区域
        delete_area = current_select
        print(f"准备删除区域: {delete_area}")
        delete_area.delete_content()
        print("内容已删除")
    except Exception as e:
        print(f"删除失败: {e}")
    input("请确认指定区域内容已被删除，按Enter继续...")

    #完整工作流
    print("\n测试4：完整工作流测试")
    try:
        print("1. 创建行选择")
        workflow_select = ArrangementSelection.line_at(2500, (0, 3))
        print("2. 设置到项目")
        workflow_select.set_selection()
        print("3. 转换为范围选择")
        range_select = ArrangementSelection.range_from(2500, 3500, (0, 3))
        print("4. 设置新范围")
        range_select.set_selection()
        print("5. 删除内容")
        range_select.delete_content()
    except Exception as e:
        print(f"工作流执行失败: {e}")
    input("请确认完整工作流执行正确，按Enter继续...")

    print("\n===== 测试完成 =====")