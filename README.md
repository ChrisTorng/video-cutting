# video-cutting

![Project preview](docs/project-preview.webp)

Actual command output with a generated silent test-pattern video.

Cut and join selected video ranges using FFmpeg. Supports crossfades, retimed SRT subtitles, burned-in subtitles and YouTube chapters.

## Usage

Install Python and FFmpeg (on PATH), then:

```sh
python video-cutting.py input.mp4 time-ranges.txt
python video-cutting.py input.mp4 time-ranges.txt -o output.mp4 -ov 0.5 -s subtitles.srt -c chapters.txt
```

Ranges, in chronological order without overlaps:

```text
-0:20
1:30-2:45
5:00-
```

Times accept hours:minutes:seconds, minutes:seconds or seconds (fractional seconds supported).

- `-o`: output filename.
- `-ov`: overlap/crossfade seconds between segments; must be shorter than the smallest segment.
- `-s`: retime subtitles and save an SRT file.
- `-e`: burn subtitles into the output.
- `-c`: retime YouTube chapters from a text file (one timestamp and title per line).

Without crossfades or burned-in subtitles, streams can be copied; otherwise the tool re-encodes video/audio. Output SRT and chapter files use the video basename.

## License

[MIT License](LICENSE).
