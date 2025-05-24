import argparse
import ffmpeg
import os
import re
import tempfile
from typing import List, Tuple

def parse_time(time_str: str) -> float:
    # Adjusted regex to handle M:S and M:S.ms
    match = re.fullmatch(r"(\d+):(\d+(?:\.\d+)?)", time_str)
    if not match:
        # If no match, try to parse as seconds directly (for inputs like "120")
        try:
            return float(time_str)
        except ValueError:
            raise ValueError(f"Invalid time format: {time_str}. Expected M:S, M:S.ms, or seconds.")

    m, s = match.groups()
    result = int(m) * 60 + float(s)
    return result

def parse_time_ranges_file(filepath: str, video_duration: float = None) -> List[Tuple[float, float]]:
    with open(filepath, 'r', encoding='utf-8') as f:
        lines = [line.strip() for line in f if line.strip()]
    ranges = []
    for line in lines:
        # 支援開放時間範圍格式：-0:20, 0:30-, 0:10-0:20
        if line.startswith('-'):
            # 格式：-0:20 (從開始到指定時間)
            end_time_str = line[1:]
            start, end = 0, parse_time(end_time_str)
        elif line.endswith('-'):
            # 格式：0:30- (從指定時間到結尾)
            start_time_str = line[:-1]
            if video_duration is None:
                raise ValueError(f"Cannot use open-ended time range '{line}' without video duration information")
            start, end = parse_time(start_time_str), video_duration
        else:
            # 傳統格式：0:10-0:20
            m = re.match(r'([\d:.]+)-([\d:.]+)', line)
            if not m:
                raise ValueError(f"Invalid time range: {line}")
            start, end = parse_time(m.group(1)), parse_time(m.group(2))
        
        if start >= end:
            raise ValueError(f"Start time >= end time: {line}")
        ranges.append((start, end))
    
    # 檢查排序與重疊
    for i in range(1, len(ranges)):
        if ranges[i-1][1] > ranges[i][0]:
            raise ValueError("Time ranges are not sorted or overlap")
    return ranges

def get_min_duration(ranges: List[Tuple[float, float]]) -> float:
    return min(end - start for start, end in ranges)

def get_video_duration(video_file: str) -> float:
    """獲取影片的總長度（秒）"""
    try:
        probe = ffmpeg.probe(video_file)
        duration = float(probe['format']['duration'])
        return duration
    except Exception as e:
        raise ValueError(f"無法獲取影片長度: {e}")

def adjust_subtitle_for_segment(srt_file, segment_start, segment_end, segment_offset, output_srt):
    """為單個片段調整字幕時間"""
    # 讀取原始字幕
    with open(srt_file, 'r', encoding='utf-8') as f:
        srt_lines = f.readlines()
    
    pattern = re.compile(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})')
    def srt_time_to_sec(h, m, s, ms):
        return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000
    
    def sec_to_srt_time(sec):
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        ms = int(round((sec - int(sec)) * 1000))
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    
    # 解析字幕
    new_srt = []
    idx = 1
    
    for i in range(len(srt_lines)):
        line = srt_lines[i]
        if '-->' in line:
            t1, t2 = line.split('-->')
            m1 = pattern.findall(t1.strip())
            m2 = pattern.findall(t2.strip())
            if m1 and m2:
                st = srt_time_to_sec(*m1[0])
                et = srt_time_to_sec(*m2[0])
                
                # 若字幕在此片段範圍內
                if st < segment_end and et > segment_start:
                    # 調整時間到片段開始為 0
                    adjusted_st = max(st, segment_start) - segment_start + segment_offset
                    adjusted_et = min(et, segment_end) - segment_start + segment_offset
                    
                    # 確保調整後的時間是有效的
                    if adjusted_et > adjusted_st:
                        new_st = sec_to_srt_time(adjusted_st)
                        new_et = sec_to_srt_time(adjusted_et)
                        new_srt.append(f"{idx}\n")
                        new_srt.append(f"{new_st} --> {new_et}\n")
                        
                        # 取出字幕內容
                        j = i + 1
                        while j < len(srt_lines) and srt_lines[j].strip():
                            new_srt.append(srt_lines[j])
                            j += 1
                        new_srt.append('\n')
                        idx += 1
    
    with open(output_srt, 'w', encoding='utf-8') as f:
        f.writelines(new_srt)

def convert_srt_to_ass_with_style(srt_file, ass_file):
    """將 SRT 檔案轉換為 ASS 格式並設定右上角樣式"""
    # 讀取 SRT 檔案
    with open(srt_file, 'r', encoding='utf-8') as f:
        srt_content = f.read()
    
    # 解析 SRT
    import re
    pattern = re.compile(r'(\d+)\n(\d{2}):(\d{2}):(\d{2}),(\d{3}) --> (\d{2}):(\d{2}):(\d{2}),(\d{3})\n(.*?)(?=\n\d+\n|\Z)', re.DOTALL)
    matches = pattern.findall(srt_content)
    
    # 建立 ASS 檔案
    ass_content = """[Script Info]
Title: Embedded Subtitle
ScriptType: v4.00+

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,20,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,0,9,10,10,10,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    
    def srt_time_to_ass_time(h, m, s, ms):
        """將 SRT 時間格式轉換為 ASS 時間格式"""
        total_seconds = int(h) * 3600 + int(m) * 60 + int(s)
        centiseconds = int(ms) // 10
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        return f"{hours:01}:{minutes:02}:{seconds:02}.{centiseconds:02}"
    
    for match in matches:
        start_time = srt_time_to_ass_time(match[1], match[2], match[3], match[4])
        end_time = srt_time_to_ass_time(match[5], match[6], match[7], match[8])
        text = match[9].strip().replace('\n', '\\N')
        
        ass_content += f"Dialogue: 0,{start_time},{end_time},Default,,0,0,0,,{text}\n"
    
    with open(ass_file, 'w', encoding='utf-8') as f:
        f.write(ass_content)

def cut_and_fade_segments(video_file, ranges, overlap_time, temp_dir, embed_subtitle=None):
    segment_files = []
    total_segments = len(ranges)
    
    for idx, (start, end) in enumerate(ranges):
        duration = end - start
        seg_path = os.path.join(temp_dir, f'segment_{idx}.mp4')
        
        # 準備輸入
        input_video = ffmpeg.input(video_file, ss=start, t=duration)
        
        # 準備濾鏡
        filters = []
        
        # 處理淡入淡出 - 只在中間剪接連接處，不在開頭和結尾
        if overlap_time > 0:
            # 只有非第一個片段才加淡入效果
            if idx > 0:
                fade_in = f"fade=t=in:st=0:d={overlap_time}"
                filters.append(fade_in)
            
            # 只有非最後一個片段才加淡出效果
            if idx < total_segments - 1:
                fade_out = f"fade=t=out:st={duration-overlap_time}:d={overlap_time}"
                filters.append(fade_out)
        
        # 處理內嵌字幕
        if embed_subtitle:
            # 為每個片段建立調整後的字幕檔案
            adjusted_subtitle_path = os.path.join(temp_dir, f'subtitle_{idx}.srt')
            adjust_subtitle_for_segment(embed_subtitle, start, end, 0, adjusted_subtitle_path)
            
            # 檢查字幕檔案是否存在且不為空
            if os.path.exists(adjusted_subtitle_path) and os.path.getsize(adjusted_subtitle_path) > 0:
                # 將 SRT 轉換為 ASS
                adjusted_ass_path = os.path.join(temp_dir, f'subtitle_{idx}.ass')
                convert_srt_to_ass_with_style(adjusted_subtitle_path, adjusted_ass_path)
                
                # 使用 ASS 濾鏡
                subtitle_path_unix = adjusted_ass_path.replace('\\', '/').replace(':', '\\:')
                subtitle_filter = f"ass='{subtitle_path_unix}'"
                filters.append(subtitle_filter)
        
        # 組合影片濾鏡
        vf = ','.join(filters) if filters else None
        
        # 組合音訊濾鏡 - 只在中間剪接連接處
        af = None
        if overlap_time > 0:
            audio_filters = []
            # 只有非第一個片段才加音訊淡入效果
            if idx > 0:
                audio_filters.append(f"afade=t=in:st=0:d={overlap_time}")
            
            # 只有非最後一個片段才加音訊淡出效果
            if idx < total_segments - 1:
                audio_filters.append(f"afade=t=out:st={duration-overlap_time}:d={overlap_time}")
            
            if audio_filters:
                af = ','.join(audio_filters)
        
        # 輸出設定
        output_args = {
            'movflags': 'faststart'
        }
        
        if vf or af or embed_subtitle:
            # 需要重新編碼
            output_args.update({
                'vcodec': 'libx264',
                'acodec': 'aac'
            })
            if vf:
                output_args['vf'] = vf
            if af:
                output_args['af'] = af
        else:
            # 可以使用 copy 模式
            output_args.update({
                'vcodec': 'copy',
                'acodec': 'copy'
            })
        
        (
            input_video
            .output(seg_path, **output_args)
            .overwrite_output()
            .run()
        )
        
        segment_files.append(seg_path)
    return segment_files

def concat_segments(segment_files, output_file):
    # 建立 concat 檔案
    concat_file = output_file + '.concat.txt'
    with open(concat_file, 'w', encoding='utf-8') as f:
        for seg in segment_files:
            abs_path = os.path.abspath(seg).replace('\\', '/')
            f.write(f"file '{abs_path}'\n")
    
    try:
        (
            ffmpeg
            .input(concat_file, format='concat', safe=0)
            .output(output_file, c='copy', movflags='faststart')
            .overwrite_output()
            .run()
        )
    finally:
        if os.path.exists(concat_file):
            os.remove(concat_file)

def adjust_subtitle(srt_file, ranges, output_srt):
    # 讀取原始字幕
    with open(srt_file, 'r', encoding='utf-8') as f:
        srt_lines = f.readlines()
    
    pattern = re.compile(r'(\d{2}):(\d{2}):(\d{2}),(\d{3})')
    def srt_time_to_sec(h, m, s, ms):
        return int(h)*3600 + int(m)*60 + int(s) + int(ms)/1000
    def sec_to_srt_time(sec):
        h = int(sec // 3600)
        m = int((sec % 3600) // 60)
        s = int(sec % 60)
        ms = int(round((sec - int(sec)) * 1000))
        return f"{h:02}:{m:02}:{s:02},{ms:03}"
    
    # 解析字幕區間
    new_srt = []
    idx = 1
    
    for seg_idx, (start, end) in enumerate(ranges):
        seg_offset = sum(r[1]-r[0] for r in ranges[:seg_idx])
        
        for i in range(len(srt_lines)):
            line = srt_lines[i]
            if '-->' in line:
                t1, t2 = line.split('-->')
                m1 = pattern.findall(t1.strip())
                m2 = pattern.findall(t2.strip())
                if m1 and m2:
                    st = srt_time_to_sec(*m1[0])
                    et = srt_time_to_sec(*m2[0])
                    
                    # 若字幕在此片段範圍內
                    if st < end and et > start:
                        # 調整時間邊界
                        adjusted_st = max(st, start) - start + seg_offset
                        adjusted_et = min(et, end) - start + seg_offset
                        
                        # 確保調整後的時間是有效的
                        if adjusted_et > adjusted_st:
                            new_st = sec_to_srt_time(adjusted_st)
                            new_et = sec_to_srt_time(adjusted_et)
                            new_srt.append(f"{idx}\n")
                            new_srt.append(f"{new_st} --> {new_et}\n")
                            
                            # 取出字幕內容
                            j = i + 1
                            while j < len(srt_lines) and srt_lines[j].strip():
                                new_srt.append(srt_lines[j])
                                j += 1
                            new_srt.append('\n')
                            idx += 1
    
    with open(output_srt, 'w', encoding='utf-8') as f:
        f.writelines(new_srt)

def parse_youtube_chapters_file(filepath: str) -> List[Tuple[float, str]]:
    """解析 YouTube 章節設定檔
    
    格式範例：
    00:00 開場介紹
    01:23 主題一：功能說明
    05:45 主題二：實際操作
    
    Returns:
        List[Tuple[float, str]]: [(時間戳(秒), 章節標題), ...]
    """
    chapters = []
    with open(filepath, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            
            # 解析格式：時間 章節標題
            # 支援 h:m:s, m:s 格式
            match = re.match(r'^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$', line)
            if not match:
                raise ValueError(f"章節檔第 {line_num} 行格式錯誤: {line}")
            
            time_str, title = match.groups()
            
            # 解析時間 (支援 h:m:s 和 m:s 格式)
            time_parts = time_str.split(':')
            if len(time_parts) == 3:  # h:m:s
                h, m, s = map(int, time_parts)
                timestamp = h * 3600 + m * 60 + s
            elif len(time_parts) == 2:  # m:s
                m, s = map(int, time_parts)
                timestamp = m * 60 + s
            else:
                raise ValueError(f"章節檔第 {line_num} 行時間格式錯誤: {time_str}")
            
            chapters.append((timestamp, title))
    
    # 檢查章節是否按時間順序排列
    for i in range(1, len(chapters)):
        if chapters[i][0] <= chapters[i-1][0]:
            raise ValueError(f"章節時間必須按順序排列: {chapters[i-1][1]} -> {chapters[i][1]}")
    
    return chapters

def adjust_youtube_chapters(chapters_file: str, ranges: List[Tuple[float, float]], output_chapters: str):
    """調整 YouTube 章節設定檔時間對應切割後的影片
    
    Args:
        chapters_file: 原始章節設定檔路徑
        ranges: 時間切割範圍列表
        output_chapters: 輸出章節設定檔路徑
    """
    # 解析原始章節
    try:
        original_chapters = parse_youtube_chapters_file(chapters_file)
    except Exception as e:
        print(f"章節檔解析錯誤: {e}")
        return
    
    new_chapters = []
    current_offset = 0
    
    # 處理每個切割範圍
    for seg_idx, (start, end) in enumerate(ranges):
        # 找出在此範圍內的章節
        for timestamp, title in original_chapters:
            if start <= timestamp < end:
                # 調整時間到新的偏移位置
                adjusted_time = timestamp - start + current_offset
                new_chapters.append((adjusted_time, title))
        
        # 更新偏移量為目前所有片段的總長度
        current_offset += (end - start)
    
    # 如果沒有找到任何章節，至少建立一個預設章節
    if not new_chapters:
        new_chapters.append((0, "影片內容"))
    
    # 確保第一個章節從 0:00 開始
    if new_chapters and new_chapters[0][0] > 0:
        new_chapters.insert(0, (0, "開始"))
    
    # 輸出新的章節檔案
    with open(output_chapters, 'w', encoding='utf-8') as f:
        for timestamp, title in new_chapters:
            # 將秒數轉換為 m:s 格式
            minutes = int(timestamp // 60)
            seconds = int(timestamp % 60)
            f.write(f"{minutes:02d}:{seconds:02d} {title}\n")
    
    print(f"YouTube 章節檔已建立: {output_chapters}")

def main():
    parser = argparse.ArgumentParser(description='影片切割工具')
    parser.add_argument('video_file', help='輸入影片檔')
    parser.add_argument('time_ranges_file', help='時間切割檔')
    parser.add_argument('-o', '--output', help='輸出 mp4 檔名')
    parser.add_argument('-ov', '--overlap', type=float, default=0, help='重叠漸變時間(秒)')
    parser.add_argument('-s', '--subtitle', help='字幕檔 (srt) - 輸出為獨立檔案')
    parser.add_argument('-e', '--embed-subtitle', help='內嵌字幕檔 (srt) - 燒錄到影片右上角')
    parser.add_argument('-c', '--chapters', help='YouTube 章節設定檔 - 依時間切割調整並輸出')
    args = parser.parse_args()

    # 獲取影片長度以支援開放時間範圍
    try:
        video_duration = get_video_duration(args.video_file)
        print(f"影片總長度: {video_duration:.2f} 秒")
    except Exception as e:
        print(f"無法獲取影片資訊: {e}")
        exit(1)

    # 解析時間切割檔
    try:
        ranges = parse_time_ranges_file(args.time_ranges_file, video_duration)
    except Exception as e:
        print(f"時間切割檔錯誤: {e}")
        exit(1)
    
    min_dur = get_min_duration(ranges)
    if args.overlap > min_dur:
        print("漸變時間不可大於最小切割區間")
        exit(1)
    
    # 決定輸出檔名
    if args.output:
        output_file = args.output
    else:
        base = os.path.splitext(os.path.basename(args.time_ranges_file))[0]
        output_file = base + '.mp4'
    
    with tempfile.TemporaryDirectory() as temp_dir:
        # 切割片段
        segment_files = cut_and_fade_segments(args.video_file, ranges, args.overlap, temp_dir, args.embed_subtitle)
        # 合併片段
        concat_segments(segment_files, output_file)
        
        # 處理字幕輸出檔案
        if args.subtitle:
            # 建立 SRT 檔案名稱（與影片檔同名但副檔名為 .srt）
            srt_output = os.path.splitext(output_file)[0] + '.srt'
            adjust_subtitle(args.subtitle, ranges, srt_output)
            print(f"字幕檔已建立: {srt_output}")
        
        # 處理章節檔案
        if args.chapters:
            # 建立章節檔案名稱（與影片檔同名但副檔名為 .chapters）
            chapters_output = os.path.splitext(output_file)[0] + '.chapters'
            adjust_youtube_chapters(args.chapters, ranges, chapters_output)
            print(f"章節檔已建立: {chapters_output}")

    print(f"影片輸出完成: {output_file}")
    if args.embed_subtitle:
        print(f"內嵌字幕已加入影片右上角位置")

if __name__ == '__main__':
    main()