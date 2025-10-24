from ACE_script import *

def create_rising_scale():
    """创建逐渐上升的音符序列"""
    notes = []
    start_pos = 0
    note_duration = 480  
    note_gap = 480  
    
    pitches = [
        62, 64, 65, 67, 69, 71, 72      
    ]
    
    for i, pitch in enumerate(pitches):
        pos = start_pos + i * note_gap
        note = AceNote(pos=pos, dur=note_duration, pitch=pitch)
        notes.append(note)
    
    return notes

def main():
    print("创建逐渐上升的音符序列...")
    notes = create_rising_scale()
    # 创建序列对象
    sequence = AceNoteSequence.from_notes(notes, offset=0)
    # 添加到项目
    sequence.set_to_project()
    
    print("音符序列添加完成！")

if __name__ == "__main__":
    main()