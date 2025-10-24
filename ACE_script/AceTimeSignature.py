from dataclasses import dataclass
from typing import Literal
from ACE_script.mcp_client import _get_client

@dataclass(frozen=True)
class TimeSignatureEntry:
    bar_pos: int          # 起始小节位置（0 起）
    numerator: int        # 每小节拍数（2–8）
    denominator: Literal[2, 4, 8, 16, 32]  # 单位拍的音符类型

    def __post_init__(self):
        if not (2 <= self.numerator <= 8):
            raise ValueError("Numerator must be between 2 and 8")
        if self.denominator not in (2, 4, 8, 16, 32):
            raise ValueError("Denominator must be one of: 2, 4, 8, 16, 32")

    def __str__(self) -> str:
        return f"{self.numerator}/{self.denominator} @ bar {self.bar_pos}"

    @property
    def beats_per_bar(self) -> int:
        """每小节多少拍"""
        return self.numerator

    @property
    def beat_unit(self) -> int:
        """单位拍对应的音符时值（如 4 = 四分音符）"""
        return self.denominator
    
    
from typing import List, Optional

class AceTimeSignature:
    def __init__(self, entries: List[TimeSignatureEntry]):
        if not entries:
            raise ValueError("At least one time signature entry is required")
        # 按小节位置排序（工具要求）
        self._entries = sorted(entries, key=lambda e: e.bar_pos)
        # 验证无重复 bar_pos
        bars = [e.bar_pos for e in self._entries]
        if len(bars) != len(set(bars)):
            raise ValueError("Duplicate barPos in time signature list")

    @classmethod
    def get_current(cls) -> "AceTimeSignature":
        """从当前项目读取拍号列表"""
        raw_data = _get_client().call_tool("get_timesignature_list", {})
        print(raw_data)
        raw_list = raw_data["structuredContent"]["signatures"]
        entries = [
            TimeSignatureEntry(
                bar_pos=item["barPos"],
                numerator=item["numerator"],
                denominator=item["denominator"]
            )
            for item in raw_list
        ]
        return cls(entries)

    def set_to_project(self):
        """将当前拍号写入项目（覆盖全部）"""
        raw_input = [
            {
                "barPos": e.bar_pos,
                "numerator": e.numerator,
                "denominator": e.denominator
            }
            for e in self._entries
        ]
        _get_client().call_tool("set_timesignature_list", {"signatures": raw_input})

    def get_signature_at_bar(self, bar: int) -> TimeSignatureEntry:
        """获取指定小节生效的拍号（考虑变拍）"""
        # 找到最后一个 bar_pos <= bar 的条目
        applicable = None
        for entry in self._entries:
            if entry.bar_pos <= bar:
                applicable = entry
            else:
                break
        if applicable is None:
            raise ValueError(f"No time signature defined before bar {bar}")
        return applicable

    def is_constant(self) -> bool:
        """是否全程同一拍号？"""
        return len(self._entries) == 1 and self._entries[0].bar_pos == 0

    def get_constant_signature(self) -> Optional[TimeSignatureEntry]:
        """若为恒定拍号，返回该拍号；否则返回 None"""
        return self._entries[0] if self.is_constant() else None

    def __len__(self) -> int:
        return len(self._entries)

    def __iter__(self):
        return iter(self._entries)

    def __repr__(self) -> str:
        sigs = ", ".join(str(e) for e in self._entries)
        return f"AceTimeSignature([{sigs}])"
    
if __name__ == "__main__":
    print("测试1：创建基本拍号")
    # 创建4/4拍的拍号（从第0小节开始）
    basic_sig = TimeSignatureEntry(bar_pos=0, numerator=4, denominator=4)
    print(f"创建拍号: {basic_sig}")
    print(f"每小节拍数: {basic_sig.beats_per_bar}")
    print(f"单位拍时值: {basic_sig.beat_unit}")
    ace_sig = AceTimeSignature([basic_sig])
    ace_sig.set_to_project()
    input("请确认拍号信息正确，按Enter继续...")

    print("\n测试2：创建变拍序列")
    # 创建变拍序列：4/4 -> 3/4 -> 7/8
    changing_sigs = [
        TimeSignatureEntry(0, 4, 4),
        TimeSignatureEntry(8, 3, 4),
        TimeSignatureEntry(16, 7, 8)
    ]
    ace_sig = AceTimeSignature(changing_sigs)
    print(f"变拍序列: {ace_sig}")
    ace_sig.set_to_project()
    input("请确认变拍序列正确，按Enter继续...")

    print("\n测试3：测试拍号查询")
    print(f"第0小节的拍号: {ace_sig.get_signature_at_bar(0)}")
    print(f"第8小节的拍号: {ace_sig.get_signature_at_bar(8)}")
    print(f"第15小节的拍号: {ace_sig.get_signature_at_bar(15)}")
    print(f"第16小节的拍号: {ace_sig.get_signature_at_bar(16)}")
    input("请确认各小节拍号查询结果正确，按Enter继续...")

    print("\n测试4：恒定拍号检测")
    print(f"当前是否为恒定拍号: {ace_sig.is_constant()}")
    input("请确认恒定拍号检测正确，按Enter继续...")

    print("\n测试5：从项目读取拍号")
    try:
        project_sig = AceTimeSignature.get_current()
        print(f"项目当前拍号: {project_sig}")
        print(f"拍号数量: {len(project_sig)}")
    except Exception as e:
        print(f"读取失败: {e}")
    input("请确认读取结果正确，按Enter继续...")

    print("\n测试完成")