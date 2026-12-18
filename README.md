# termstill

把终端输出（含 ANSI 颜色）渲染成 PNG 截图，类似 [termshot](https://github.com/homeport/termshot)。
纯 Python 实现，唯一外部依赖是 **Pillow**。

## 安装

```sh
pip install .        # 或 pip install -e .  开发模式
```

## 用法

```sh
# 在伪终端里运行命令并截图（程序会以为自己在终端里，保留颜色）
termstill -- ls --color=auto -la

# 截图中带上 "$ 命令" 提示行，指定输出文件
termstill -c -f ls.png -- ls -la

# 从管道 / 文件读取 ANSI 文本
git -c color.ui=always log --oneline -5 | termstill -f log.png
termstill -r output.ansi -f out.png
```

| 选项 | 说明 |
| --- | --- |
| `-f, --filename PATH` | 输出文件，默认 `out.png` |
| `-c, --show-cmd` | 在截图上方显示 `$ command` |
| `-r, --raw-read FILE` | 从文件读取 ANSI（`-` 表示 stdin） |
| `-C, --columns N` | 终端宽度，默认取当前终端宽度或 80 |
| `--font PATH` | 指定字体文件 |
| `--font-size N` | 字号，默认 14 |
| `--padding N` | 内边距，默认 16 |
| `--scale N` | 像素缩放倍数，默认 2（高清） |
| `-p, --passthrough` | 同时把命令输出打印到当前终端 |

运行命令时，termstill 的退出码就是被运行命令的退出码。

## 说明

- 支持：16 / 256 / 24-bit 颜色，粗体、暗淡、斜体、下划线、删除线、反显；
  `\r` 覆盖（进度条）、退格、制表符、自动折行、光标移动与清行；
  中文等宽字符占两列。OSC（标题、超链接）等其他控制序列会被忽略。
- 字体：优先使用 fontconfig 找到的等宽字体（`fc-list :spacing=mono`），
  其次是常见路径（DejaVu Sans Mono、Menlo、Consolas…）。
  缺字（如中文、emoji）时自动通过 `fc-match :charset=` 查找可用的回退字体。
  如果中文显示为方框，请安装中文字体（如 Noto Sans CJK、文泉驿）。
- 命令在伪终端中运行，不接收键盘输入；`PAGER`/`GIT_PAGER` 被设为 `cat` 以免卡在分页器。
  Windows 没有 pty，会退回到普通管道（部分程序可能不输出颜色）。

## 测试

```sh
python -m unittest discover tests
```
