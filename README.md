# 影片切割工具 (Video Cutting Tool)

一個基於 FFmpeg 的專業影片切割工具，支援多種時間格式、漸變效果和字幕處理功能。

## 功能特色

- ✅ **靈活的時間格式**：支援 `h:m:s.fff` 格式以及開放式時間範圍
- ✅ **完整品質保留**：優先使用 copy 模式，保持原影片品質
- ✅ **漸變效果**：支援片段間的影片和音訊淡入淡出效果
- ✅ **雙字幕支援**：獨立字幕檔輸出 + 內嵌字幕燒錄
- ✅ **YouTube 章節**：自動調整章節時間對應切割後的影片
- ✅ **智慧時間校正**：自動調整字幕時間對應切割後的影片
- ✅ **批次處理**：一次處理多個時間範圍片段

## 系統需求

- Python 3.7+
- FFmpeg
- ffmpeg-python 函式庫

## 安裝

1. 安裝 FFmpeg：
   ```bash
   # Windows (使用 chocolatey)
   choco install ffmpeg
   
   # 或下載官方版本：https://ffmpeg.org/download.html
   ```

2. 安裝 Python 相依套件：
   ```bash
   pip install -r requirements.txt
   ```

## 使用方法

### 基本語法
```bash
python video-cutting.py <影片檔> <時間切割檔> [選項]
```

### 選項參數
- `-o, --output`：指定輸出影片檔名（預設：使用時間切割檔名）
- `-ov, --overlap`：設定漸變時間（秒，預設：0）
- `-s, --subtitle`：指定字幕檔，輸出為獨立 .srt 檔案
- `-e, --embed-subtitle`：指定字幕檔，內嵌燒錄到影片右上角
- `-c, --chapters`：指定 YouTube 章節設定檔，依時間切割調整並輸出

### 時間切割檔格式

時間切割檔每行代表一個要保留的時間範圍，支援以下格式：

#### 傳統格式
```
0:1-0:2          # 從 1 秒到 2 秒
1:02-3:40.567    # 從 1 分 2 秒到 3 分 40.567 秒
2:34:56.1-2:34:57 # 從 2 小時 34 分 56.1 秒到 2 小時 34 分 57 秒
```

#### 開放式格式
```
-0:20     # 從開始到 20 秒
0:30-     # 從 30 秒到結尾
```

#### 時間格式支援
- `h:m:s.fff`：小時:分鐘:秒.毫秒
- `m:s.fff`：分鐘:秒.毫秒
- `s`：純秒數

**注意事項：**
- 時間範圍必須按順序排列
- 不可有重疊的時間範圍
- 漸變時間不可大於最小切割區間長度

## 使用範例

### 1. 基本切割
```bash
python video-cutting.py input.mp4 time-ranges.txt
```

### 2. 指定輸出檔名
```bash
python video-cutting.py input.mp4 time-ranges.txt -o output.mp4
```

### 3. 加入漸變效果
```bash
python video-cutting.py input.mp4 time-ranges.txt -ov 0.5
```

### 4. 處理字幕（輸出獨立檔案）
```bash
python video-cutting.py input.mp4 time-ranges.txt -s subtitle.srt
```

### 5. 內嵌字幕到影片
```bash
python video-cutting.py input.mp4 time-ranges.txt -e subtitle.srt
```

### 6. 處理 YouTube 章節
```bash
python video-cutting.py input.mp4 time-ranges.txt -c chapters.txt
```

### 7. 完整功能組合
```bash
python video-cutting.py input.mp4 time-ranges.txt -o final.mp4 -ov 1.0 -s subtitle.srt -e burn-subtitle.srt -c chapters.txt
```

## 時間切割檔範例

建立一個 `time-ranges.txt` 檔案：
```
-0:20      # 保留開頭到 20 秒
1:30-2:45  # 保留 1 分 30 秒到 2 分 45 秒
5:00-      # 保留 5 分鐘到結尾
```

## YouTube 章節檔範例

建立一個 `chapters.txt` 檔案：
```
00:00 開場介紹
01:23 主題一：功能說明
05:45 主題二：實際操作
08:30 主題三：進階技巧
12:15 結語與總結
```

**章節檔格式說明：**
- 每行格式：`時間 章節標題`
- 時間支援 `h:m:s` 或 `m:s` 格式
- 章節必須按時間順序排列
- 工具會自動調整章節時間對應切割後的影片

## 輸出檔案

執行後會產生：
- **影片檔**：`output.mp4`（或指定的檔名）
- **字幕檔**（如有 `-s` 參數）：與影片檔同名的 `.srt` 檔案
- **章節檔**（如有 `-c` 參數）：與影片檔同名的 `.chapters` 檔案

## 字幕處理說明

### 獨立字幕檔 (`-s`)
- 自動調整時間戳記對應切割後的影片
- 輸出標準 SRT 格式
- 適合上傳 YouTube 等平台

### 內嵌字幕 (`-e`)
- 燒錄在影片右上角邊緣位置
- 不會與預設字幕位置重疊
- 無法後續編輯，但相容性最佳

## YouTube 章節處理說明

### 章節檔案 (`-c`)
- 自動調整章節時間戳記對應切割後的影片
- 保持章節標題不變
- 輸出格式相容 YouTube 章節規範
- 如果第一個章節不是從 0:00 開始，會自動加入「開始」章節
- 如果切割範圍內沒有任何章節，會自動建立「影片內容」章節

## 漸變效果說明

設定 `-ov` 參數後：
- **影片**：片段連接處會有淡入淡出效果
- **音訊**：片段連接處會有音訊淡入淡出效果
- **位置**：只在中間剪接連接處，不在開頭和結尾

## 效能最佳化

- **無漸變/字幕**：使用 `copy` 模式，處理速度極快
- **有漸變/字幕**：需要重新編碼，使用 H.264/AAC 格式
- **大檔案**：使用暫存目錄避免記憶體問題

## 疑難排解

### 常見問題

1. **FFmpeg 未安裝**
   ```
   錯誤：'ffmpeg' 不是內部或外部指令
   解決：安裝 FFmpeg 並確保在 PATH 中
   ```

2. **時間格式錯誤**
   ```
   錯誤：Invalid time format
   解決：檢查時間格式是否符合 h:m:s.fff 或 m:s.fff
   ```

3. **時間範圍重疊**
   ```
   錯誤：Time ranges are not sorted or overlap
   解決：確保時間範圍按順序排列且無重疊
   ```

4. **漸變時間過長**
   ```
   錯誤：漸變時間不可大於最小切割區間
   解決：減少 -ov 參數值或增加切割區間長度
   ```

## MIT 授權

請參考 [LICENSE](LICENSE) 檔案。

## 開發資訊

- 開發語言：Python 3
- 主要相依：ffmpeg-python
- 支援平台：Windows, macOS, Linux