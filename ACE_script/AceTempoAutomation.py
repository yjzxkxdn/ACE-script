from typing import List, Optional
from dataclasses import dataclass
from ACE_script.mcp_client import _get_client

@dataclass
class TempoPoint:
    pos: int          # ticks
    bpm: float        # 1–1000
    bend: float = 0.0 # 0.0 = linear

class AceTempoAutomation:
    def __init__(self, points: List[TempoPoint]):
        if not points:
            raise ValueError("Tempo automation must have at least one point")
        self._points = sorted(points, key=lambda p: p.pos)
        self._validate()

    @classmethod
    def get_from_project(cls) -> "AceTempoAutomation":
        """从当前项目加载速度自动化"""
        raw_data = _get_client().call_tool("get_tempo_automation", {})
        if "structuredContent" in raw_data:
            structured_content = raw_data["structuredContent"]
            raw_points = structured_content.get("points", [])
        else:
            raw_points = []
            
        points = [
            TempoPoint(
                pos=p["pos"],
                bpm=p["value"],
                bend=p.get("bend", 0.0)
            )
            for p in raw_points
        ]
        return cls(points)

    @classmethod
    def constant_bpm(cls, bpm: float) -> "AceTempoAutomation":
        """创建恒定速度自动化（最常见场景）"""
        return cls([TempoPoint(pos=0, bpm=bpm)])

    def set_to_project(self):
        """将当前自动化写入项目"""
        raw_points = [
            {"pos": p.pos, "value": p.bpm, "bend": p.bend}
            for p in self._points
        ]
        _get_client().call_tool("set_tempo_automation", {"points": raw_points})

    # --- 高层操作方法 ---
    def get_current_bpm(self) -> float:
        """获取位置 0 的 BPM（通常代表初始速度）"""
        return self._points[0].bpm

    def set_constant_bpm(self, bpm: float):
        """重置为恒定速度"""
        self._points = [TempoPoint(pos=0, bpm=bpm)]

    def add_tempo_point(self, pos: int, bpm: float, bend: float = 0.0):
        """在指定位置添加变速点（自动排序）"""
        self._points.append(TempoPoint(pos=pos, bpm=bpm, bend=bend))
        self._points.sort(key=lambda p: p.pos)
        self._validate()

    def remove_tempo_point(self, pos: int):
        """删除指定位置的变速点"""
        self._points = [p for p in self._points if p.pos != pos]
        self._validate()

    def change_tempo_point_from_pos(self, pos: int, bpm: Optional[float] = None, bend: Optional[float] = None):
        """修改指定位置的变速点，如果bpm或bend为None，则不修改该值"""
        for p in self._points:
            if p.pos == pos:
                if bpm is not None:
                    p.bpm = bpm
                if bend is not None:
                    p.bend = bend
                break
        self._validate()

    def change_tempo_point_from_index(self, index: int, bpm: Optional[float] = None, bend: Optional[float] = None):
        """修改指定索引的变速点，如果bpm或bend为None，则不修改该值"""
        point = self._points[index]
        if bpm is not None:
            point.bpm = bpm
        if bend is not None:
            point.bend = bend
        self._validate()

    def get_points(self) -> List[TempoPoint]:
        return self._points.copy()

    def _validate(self):
        if not self._points:
            raise ValueError("No tempo points")
        for p in self._points:
            if not (10 <= p.bpm <= 360):
                raise ValueError(f"BPM must be between 10–360, got {p.bpm}")
            if p.pos < 0:
                raise ValueError(f"Position must be >= 0, got {p.pos}")
            
if __name__ == "__main__":
    
    print("测试1：创建恒定速度自动化并写入项目")
    # 创建恒定速度 100 BPM 的自动化
    constant_tempo = AceTempoAutomation.constant_bpm(100.0)
    constant_tempo.set_to_project()
    input("请检查项目中速度自动化是否正确，然后按 Enter 继续...")
    
    
    print("测试2：从当前项目加载自动化")
    # 从当前项目加载自动化
    project_tempo = AceTempoAutomation.get_from_project()
    print(project_tempo.get_points())
    input("请检查输出的自动化点是否正确，然后按 Enter 继续...")


    print("测试3：添加变速点并保存回项目")
    # 修改第一个点的bend=3
    project_tempo.change_tempo_point_from_index(0, bend=3)
    # 添加变速点（第 2 小节位置变为 150 BPM）
    project_tempo.add_tempo_point(
        pos=1920,  # 480 ticks/拍，4/4 拍小节
        bpm=150.0,
        bend=3   # 曲线过渡
    )

    project_tempo.add_tempo_point(
        pos=3840,
        bpm=90.0,
        bend=0 
    )

    # 保存回项目
    project_tempo.set_to_project()
    input("请检查项目中速度自动化是否正确，然后按 Enter 继续...")
    
    print("测试4：检查项目中速度自动化")
    # 检查项目bpm变化：
    tempo_data = AceTempoAutomation.get_from_project()

    print("速度变化点:")
    for point in tempo_data.get_points():
        print(f"位置: {point.pos} ticks | BPM: {point.bpm} | 曲线: {point.bend}")

    if len(tempo_data.get_points()) > 1:
        print("\n检测到变速自动化")
    else:
        print("\n当前为恒定速度")
    input("请检查输出的BPM变化是否正确，然后按 Enter 继续...")
    
    print("测试5：创建金属乐常见的 '速度急坠' 效果")
    # 创建金属乐常见的 "速度急坠" 效果
    points = [
        TempoPoint(0, 180),        # 起始速度
        TempoPoint(1440, 180),      # 维持
        TempoPoint(1500, 100, -1),  # 急坠 (强曲线变化)
        TempoPoint(1560, 100),      # 维持低速
    ]

    drop_tempo = AceTempoAutomation(points)
    drop_tempo.set_to_project()
    print("已设置速度急坠效果")
    input("请检查项目中速度自动化是否正确，然后按 Enter 继续...")
    
    print("测试6：修改和撤销")
    original = AceTempoAutomation.get_from_project()

    # 修改
    temp = AceTempoAutomation(original.get_points())
    temp.set_constant_bpm(original.get_current_bpm() * 1.2)
    temp.set_to_project()

    input("按回车恢复原始速度...")

    original.set_to_project()
    print("已恢复原始速度")
    input("请检查项目中速度自动化是否正确，然后按 Enter 继续...")
    
    print("测试7：验证异常")
    try:
        # 创建非法数据（BPM 超范围）
        invalid = AceTempoAutomation([
            TempoPoint(0, 1200)
        ])
    except ValueError as e:
        print(f"验证捕获错误: {e}")

    try:
        # 空列表测试
        empty = AceTempoAutomation([])
    except ValueError as e:
        print(f"空列表错误: {e}")
    input("按回车退出测试...")
    
    