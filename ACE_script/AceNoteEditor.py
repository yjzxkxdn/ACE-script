from typing import List, Optional, Tuple, Dict, Any
from dataclasses import dataclass, field
from ACE_script.mcp_client import _get_client

class AceNote:
    """
    ACE Studio 音符对象
    
    支持 Sing 和 Instrument 两种类型。
    """

    def __init__(
        self,
        pos: int,
        dur: int,
        pitch: int,
        *,
        lyric: Optional[str] = None,           # Sing 模式：单个音节或 '-'
        articulation: Optional[str] = None,    # Instrument 模式：演奏法
        language: Optional[str] = None,        # 仅 per-note 模式（不推荐） CHN/JPN/ENG/SPA/KOR
        uuid: Optional[str] = None,                     # 仅 per-note 模式（不推荐）
    ):
        if pos < 0:
            raise ValueError("pos 必须 >= 0")
        if dur <= 0:
            raise ValueError("dur 必须 > 0")
        if not (0 <= pitch <= 127):
            raise ValueError("pitch 必须在 0~127 范围内（MIDI 标准）")
        if lyric is not None and articulation is not None:
            raise ValueError("Sing 音符（lyric）和 Instrument 音符（articulation）不应同时设置")
            
        self.pos = pos
        self.dur = dur
        self.pitch = pitch
        self.lyric = lyric
        self.articulation = articulation
        self.language = language
        self.uuid = uuid

    def to_dict(self) -> dict:
        """转换为MCP所需的 JSON 字典"""
        d = {
            "pos": self.pos,
            "dur": self.dur,
            "pitch": self.pitch,
        }
        if self.lyric is not None:
            d["lyric"] = self.lyric
        if self.articulation is not None:
            d["articulation"] = self.articulation
        if self.language is not None:
            d["language"] = self.language
        if self.uuid is not None:
            d["uuid"] = self.uuid
        return d

    @classmethod
    def tenuto(cls, pitch: int, dur: int, pos: int = 0) -> "AceNote":
        """快捷创建一个 tenuto 音符（lyric = '-'）"""
        return cls(pos=pos, dur=dur, pitch=pitch, lyric="-")
    
    def delete(self) -> None:
        """删除这个音符（要求该音符有uuid）"""
        if self.uuid is None:
            raise ValueError("Cannot delete a note without a UUID.")
        _get_client().call_tool("delete_notes_in_editor", {"noteUuids": [self.uuid]})

    def __repr__(self) -> str:
        fields = f"pos={self.pos}, dur={self.dur}, pitch={self.pitch}"
        if self.lyric is not None:
            fields += f", lyric={self.lyric!r}"
        if self.articulation is not None:
            fields += f", articulation={self.articulation!r}"
        if self.language is not None:
            fields += f", language={self.language!r}"
        if self.uuid is not None:
            fields += f", uuid={self.uuid!r}"
        return f"AceNote({fields})"

@dataclass
class AceNoteSequence:
    """
    表示要添加到编辑器的一组音符及其上下文。
    
    支持两种模式：
      - **每音符歌词模式**：每个 AceNote 自带 lyric/articulation
      - **句子歌词模式（推荐）**：统一提供 lyric_sentence，音符仅含 pitch/dur/pos
    
    注意：两种模式互斥！不能同时设置 notes 的 lyric 和 lyric_sentence。
    """
    notes: List[AceNote]
    lyric_sentence: Optional[str] = None
    language: Optional[str] = None  # 用于句子模式
    offset: int = 0                 # 相对于标记线的偏移（ticks）

    def __post_init__(self):
        if self.offset < 0:
            raise ValueError("offset 必须 >= 0")

        has_lyric_in_notes = any(note.lyric is not None for note in self.notes)
        has_articulation_in_notes = any(note.articulation is not None for note in self.notes)

        if self.lyric_sentence is not None:
            # 句子模式：禁止每音符 lyric，但允许 articulation（Instrument）
            if has_lyric_in_notes:
                raise ValueError(
                    "在句子模式（lyric_sentence）下，AceNote 不应包含 lyric。"
                    "请将歌词统一放在 lyric_sentence 中。"
                )
            # 句子模式通常用于 Sing
        else:
            # 每音符模式：至少有一个 note 应有 lyric 或 articulation（否则用途不明）
            if not (has_lyric_in_notes or has_articulation_in_notes):

                pass 

    def set_to_project(self) -> dict:
        tool_input = {
            "notes": [note.to_dict() for note in self.notes],
            "offset": self.offset,  # 传递offset参数
        }
        
        if self.lyric_sentence is not None:
            tool_input["lyric_sentence"] = self.lyric_sentence
        if self.language is not None:
            if self.lyric_sentence is None:
                raise ValueError("language 仅在 lyric_sentence 模式下有效")
            tool_input["language"] = self.language
            
        print(tool_input)
            
        _get_client().call_tool("add_notes_in_editor", tool_input)

    @classmethod
    def from_sentence(
        cls,
        notes: List[AceNote],
        lyric_sentence: str,
        *,
        language: Optional[str] = None,
        offset: int = 0
    ) -> "AceNoteSequence":
        """
        快捷创建句子模式的音符序列。
        注意：传入的 notes 不应包含 lyric。
        """
        return cls(
            notes=notes,
            lyric_sentence=lyric_sentence,
            language=language,
            offset=offset
        )

    @classmethod
    def from_notes(
        cls,
        notes: List[AceNote],
        *,
        offset: int = 0
    ) -> "AceNoteSequence":
        """
        快捷创建每音符模式的音符序列。
        """
        return cls(notes=notes, offset=offset)
    

@dataclass
class NoteEditorSelection:
    """
    表示当前音符编辑器中的选择状态。
    
    支持：
      - 获取/设置时间范围
      - 获取/设置选中的音符（通过 UUID）
      - 删除选择
      - 查询内容
    """
    has_selection: bool
    time_range: Optional[Tuple[int, int]] = None  # (begin, end)，end 不包含
    selected_notes: List[AceNote] = field(default_factory=list)

    @classmethod
    def get_selection(cls) -> "NoteEditorSelection":
        """从编辑器获取当前选择状态"""
        resp = _get_client().call_tool("get_selection_in_editor", {})
        if not resp.get("hasSelection", False):
            return cls(has_selection=False)

        # 音符编辑器返回 selectedNotes
        notes_data = resp.get("selectedNotes", [])
        notes = [AceNote.from_dict(n) for n in notes_data]

        # 提取时间范围
        if notes:
            begin = min(n.pos for n in notes)
            end = max(n.pos + n.dur for n in notes)
            time_range = (begin, end)
        else:
            time_range = None

        return cls(
            has_selection=True,
            time_range=time_range,
            selected_notes=notes
        )

    def delete(self) -> None:
        """删除当前编辑器中的选择（音符或控制参数）"""
        if not self.has_selection:
            # 即使无音符选择，若存在时间范围选择，也可能删除参数
            # 但工具会处理，直接调用即可
            pass
        _get_client().call_tool("delete_editor_selection", {})

    @classmethod
    def set_time_range(
        cls,
        begin: int,
        end: int,
        select_notes: bool = False
    ) -> None:
        """
        设置编辑器的时间选择范围。
        
        - select_notes=True：同时选中该范围内的所有音符
        - select_notes=False：仅设置可视范围，不清除但也不选中音符
        """
        if begin < 0 or end < 0:
            raise ValueError("时间范围必须为非负整数")
        if begin > end:
            raise ValueError("begin 不能大于 end")

        _get_client().call_tool("set_editor_selection_range", {
            "rangeBegin": begin,
            "rangeEnd": end,
            "selectNotes": select_notes
        })

    @classmethod
    def select_notes_by_uuid(
        cls,
        note_uuids: List[str],
        mode: str = "replace"
    ) -> None:
        """
        基于 UUID 修改音符选择。
        
        mode:
          - "replace": 清除当前选择，仅选中指定 UUID 的音符
          - "modify": 将指定 UUID 的音符加入选择（增量）
        """
        if mode not in ("replace", "modify"):
            raise ValueError("mode 必须是 'replace' 或 'modify'")

        if mode == "replace":
            _get_client().call_tool("modify_note_selection_in_editor", {
                "mode": "replace",
                "notesToSelect": [{"uuid": uid} for uid in note_uuids]
            })
        else:  # modify
            _get_client().call_tool("modify_note_selection_in_editor", {
                "mode": "modify",
                "notesToSelect": [{"uuid": uid} for uid in note_uuids]
            })

    @classmethod
    def deselect_notes_by_uuid(cls, note_uuids: List[str]) -> None:
        """从当前选择中移除指定 UUID 的音符（仅 modify 模式）"""
        _get_client().call_tool("modify_note_selection_in_editor", {
            "mode": "modify",
            "notesToDeselect": [{"uuid": uid} for uid in note_uuids]
        })

    @staticmethod
    def get_editor_content(
        range_type: str = "all",
        custom_range: Optional[Tuple[int, int]] = None
    ) -> List[AceNote]:
        """
        获取编辑器中的音符内容。
        
        range_type: "all", "clip_region", "viewport"
        custom_range: (begin, end) 覆盖 range_type
        """
        params: Dict[str, Any] = {}
        if custom_range is not None:
            params["rangeBegin"] = custom_range[0]
            params["rangeEnd"] = custom_range[1]
        else:
            params["range"] = range_type

        resp = _get_client().call_tool("get_content_in_editor", params)
        notes_data = resp.get("notes", [])
        return [AceNote.from_dict(n) for n in notes_data]

    def get_selected_uuids(self) -> List[str]:
        """获取当前选中音符的 UUID 列表"""
        return [note.uuid for note in self.selected_notes]
    
    def to_sequence(
        self,
        pos: int = 0,
        lyric_sentence: Optional[str] = None,
        language: Optional[str] = None
    ) -> AceNoteSequence:
        
        """
        将当前选择转换为可复用的 AceNoteSequence。
        
        注意：
        - 如果原音符含 lyric，则默认使用“每音符模式”
        - 如果提供 lyric_sentence，则强制使用“句子模式”（此时忽略原 lyric）
        """
        if not self.has_selection:
            raise ValueError("无选择内容，无法转换")

        # 1. 提取原始音符属性（丢弃 UUID）
        notes = [
            AceNote(
                pos=note.pos,
                dur=note.dur,
                pitch=note.pitch,
                lyric=note.lyric,
                articulation=note.articulation,
                language=note.language  # 注意：每音符 language 很少用
            )
            for note in self.selected_notes
        ]

        # 2. 判断模式
        if lyric_sentence is not None:
            # 强制句子模式：清除所有 lyric（工具要求互斥）
            for note in notes:
                note.lyric = None
            return AceNoteSequence.from_sentence(
                notes=notes,
                lyric_sentence=lyric_sentence,
                language=language,
                pos=pos
            )
        else:
            # 每音符模式：保留原有 lyric/articulation
            return AceNoteSequence.from_notes(notes, pos=pos)
            
    def __bool__(self) -> bool:
        return self.has_selection

if __name__ == "__main__":
    print("测试1：创建音符并添加到项目")
    # 创建一些音符
    note1 = AceNote(pos=0, dur=480, pitch=60, lyric="la")
    note2 = AceNote(pos=480, dur=480, pitch=62, lyric="le")
    note3 = AceNote(pos=960, dur=480, pitch=64, lyric="li")
    
    # 创建音符序列并添加到项目
    sequence = AceNoteSequence.from_notes([note1, note2, note3])
    sequence.set_to_project()
    input("请检查项目中是否添加了三个音符，然后按 Enter 继续...")
    
    print("测试2：创建带歌词句子的音符序列")
    # 创建音符（不带歌词）
    note4 = AceNote(pos=1440, dur=480, pitch=65)
    note5 = AceNote(pos=1920, dur=480, pitch=67)
    note6 = AceNote(pos=2400, dur=480, pitch=69)
    
    # 创建带歌词句子的序列
    sentence_sequence = AceNoteSequence.from_sentence(
        notes=[note4, note5, note6],
        lyric_sentence="你好啊",
        language="CHN",
        offset = 15
    )
    print(sentence_sequence)
    sentence_sequence.set_to_project()
    input("请检查项目中是否添加了带歌词句子的三个音符，然后按 Enter 继续...")
    
    print("\n===== 测试4：音符序列异常处理 =====")
    try:
        # 尝试创建无效序列（同时设置歌词和句子）
        invalid_sequence = AceNoteSequence(
            notes=[AceNote(pos=0, dur=480, pitch=60, lyric="la")],
            lyric_sentence="无效序列"
        )
    except ValueError as e:
        print("成功捕获异常:", e)
    
    try:
        # 尝试创建无效音符（同时设置歌词和演奏法）
        invalid_note = AceNote(pos=0, dur=480, pitch=60, lyric="la", articulation="staccato")
    except ValueError as e:
        print("成功捕获异常:", e)
    
    input("按 Enter 继续测试选择操作...")
    
    print("\n===== 测试5：选择操作 =====")
    # 设置时间范围选择
    print("设置时间范围选择 (0-2000 ticks)...")
    NoteEditorSelection.set_time_range(begin=0, end=2000, select_notes=True)
    
    # 获取当前选择
    selection = NoteEditorSelection.get_selection()
    print("选择状态:", selection)
    print("选择范围:", selection.time_range)
    print("选择音符数量:", len(selection.selected_notes))
    
    if selection.selected_notes:
        print("第一个选中音符:", selection.selected_notes[0])
        print("所有选中音符的UUID:", selection.get_selected_uuids())
    
    input("按 Enter 继续测试音符选择修改...")
    
    note_with_uuid = selection.selected_notes[0] if selection.selected_notes else None
    
    # 修改选择
    if note_with_uuid.uuid:
        print("按UUID选择单个音符...")
        NoteEditorSelection.select_notes_by_uuid([note_with_uuid.uuid], mode="replace")
        new_selection = NoteEditorSelection.get_selection()
        print("新选择音符数量:", len(new_selection.selected_notes))
        print("新选择音符UUID:", new_selection.get_selected_uuids())
    
    input("按 Enter 继续测试取消选择...")
    
    # 取消选择
    if selection.selected_notes and selection.selected_notes[0].uuid:
        print("取消选择第一个音符...")
        NoteEditorSelection.deselect_notes_by_uuid([selection.selected_notes[0].uuid])
        updated_selection = NoteEditorSelection.get_selection()
        print("更新后选择音符数量:", len(updated_selection.selected_notes))
    
    input("按 Enter 继续测试获取编辑器内容...")
    
    print("\n===== 测试6：获取编辑器内容 =====")
    # 获取整个编辑器内容
    all_notes = NoteEditorSelection.get_editor_content()
    print("编辑器总音符数:", len(all_notes))
    
    # 获取自定义范围内容
    custom_range_notes = NoteEditorSelection.get_editor_content(custom_range=(0, 1000))
    print("自定义范围 (0-1000) 音符数:", len(custom_range_notes))
    
    input("按 Enter 继续测试删除操作...")
    
    print("\n===== 测试7：删除操作 =====")
    # 删除选择
    if selection:
        print("删除当前选择...")
        selection.delete()
        input("请检查选择区域是否已被删除，然后按 Enter 继续...")
    
    # 删除单个音符
    if all_notes:
        print("删除第一个音符...")
        all_notes[0].delete()
        input("请检查第一个音符是否已被删除，然后按 Enter 继续...")
    
    # 批量删除音符
    if len(all_notes) > 1:
        uuids_to_delete = [note.uuid for note in all_notes[1:3] if note.uuid]
        print(f"批量删除 {len(uuids_to_delete)} 个音符...")
        AceNote.delete_by_uuids(uuids_to_delete)
        input("请检查指定音符是否已被删除，然后按 Enter 继续...")
    
    print("\n===== 测试8：将选择转换为序列 =====")
    # 重新获取选择
    NoteEditorSelection.set_time_range(begin=0, end=3000, select_notes=True)
    selection = NoteEditorSelection.get_selection()
    
    if selection:
        # 转换为每音符模式序列
        per_note_seq = selection.to_sequence(pos=50)
        print("转换为每音符模式序列:", per_note_seq)
        
        # 转换为句子模式序列
        sentence_seq = selection.to_sequence(
            pos=100,
            lyric_sentence="转换后的歌词",
            language="en-US"
        )
        print("转换为句子模式序列:", sentence_seq)
        
        # 添加回项目
        sentence_seq.set_to_project()
        input("请检查转换后的序列是否已添加回项目，然后按 Enter 结束测试...")
    
    print("\n===== 所有测试完成！ =====")