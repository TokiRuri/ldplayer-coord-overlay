# LDCoord

[![Python](https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/downloads/windows/)
[![Platform](https://img.shields.io/badge/Platform-Windows%2010%20%2F%2011-0078D4?logo=windows&logoColor=white)](#)
[![License](https://img.shields.io/badge/License-MIT-2ea44f)](LICENSE)
[![Dependencies](https://img.shields.io/badge/Dependencies-none-brightgreen)](#)
[![Stars](https://img.shields.io/github/stars/TokiRuri/ldplayer-coord-overlay?color=yellow)](https://github.com/TokiRuri/ldplayer-coord-overlay/stargazers)

> 把鼠标放到雷电模拟器画面上，**点一下就是那个点的坐标**，显示在始终置顶的小悬浮窗里。
> A tiny always-on-top overlay that reports **in-emulator (guest) coordinates** for the point you click in an LDPlayer window.

![preview](preview.png)

写一键宏、点按脚本、UI 自动化时最烦的两件事：官方宏编辑器要先拖一个宏图标进画面才能看到坐标；安卓开发者选项里的「指针位置」在雷电 9 上又不显示。这个工具就是为了省掉这两步。

---

## 特性

- **点一下，坐标就定住**：鼠标在画面上按下左键的瞬间把坐标锁住，之后鼠标怎么移动、什么时候去点悬浮窗复制，读到的都是同一个点（不再出现「移过去就变成边缘坐标」）
- **悬停也有实时值**：底部小字始终显示鼠标当前指哪儿，用来微调、瞄准
- **直接给模拟器坐标**，不用自己减掉 52px 的窗口工具栏，也不用心算缩放比例
- **多开友好**：按窗口标题去匹配 `vms\config\leidianN.config`，自动读该实例的分辨率，改分辨率后 2 秒内自动跟上
- **任意分辨率**：960×540 到 2560×1440、16:9 与 4:3 均已实测（见下文对照表）
- **支持放大与全屏**：窗口被拉大时按比例换算，并考虑两侧黑边
- **左键复制** `x,y` 到剪贴板，**按住可拖动**窗口位置，**右键**菜单可退出
- **窗口位置不折腾**：启动时自动放到光标所在屏幕的右上角，右键菜单可再回一次（拖动只影响本次运行，不写配置）
- **单文件、零第三方依赖**：只用 Python 标准库 `ctypes` 调 Win32，不需要 pywin32 / AutoHotkey / .NET

## 快速开始

不想用 Git：直接下 [Releases](https://github.com/TokiRuri/ldplayer-coord-overlay/releases/latest) 里的 zip，解压后双击 `start.bat`。

1. 安装 [Python 3.8+](https://www.python.org/downloads/windows/)（安装时勾选 *Add Python to PATH*）
2. 双击 `start.bat`
3. 把鼠标移到雷电模拟器的游戏画面上，右上角小窗就会跟着跳数字
4. 在想要的那个点上**点一下左键**，数字就定住了；再去点悬浮窗，复制到的就是这个点

只想手动跑：`pythonw ldcoord_overlay.py`

## 操作

| 操作 | 效果 |
|---|---|
| 鼠标移到模拟器画面上 | 底部小字实时显示悬停位置 |
| 在画面上单击左键 | **锁定该点**，大号数字不再随鼠标变化（标题出现「·锁定」） |
| 左键单击悬浮窗 | 复制锁定的 `x,y` 到剪贴板（变绿提示「已复制」） |
| 按住悬浮窗拖动 | 移动窗口位置。按下后移动超过 3px 才算拖动，底部显示「拖动中…」，松手提示「位置已移动」；**位置只在本次运行内有效，不写配置文件** |
| 右键 | 复制坐标 / 取消锁定（回到实时） / 鼠标穿透 / 回到右上角 / 退出 |
| `Ctrl+Alt+F9` | 切换鼠标穿透，穿透后点不到它，只能用这个热键切回来 |

热键固定，不提供自定义；复制只能用鼠标点悬浮窗（或右键菜单）。

## 窗口位置

启动时的位置规则：

1. `config.json` 里写了有效的 `x` / `y` → 放在那里
2. 否则（`null`、没写、或坐标落在屏幕外）→ 放在**光标所在那块屏幕**的右上角

运行中可以按住悬浮窗拖动，但那只是临时挪一下，**不会写回 `config.json`**：关掉再启动还是按上面的规则定位。想固定位置就改 `x` / `y`；想把它叫回光标所在屏幕的右上角，右键点「回到右上角」。

## 为什么要「锁定」而不是实时跟随

因为读坐标和移动鼠标抢的是同一个指针。实时跟随时，你想复制就必然要把鼠标移向悬浮窗，而离开画面那一刻读数正好被路径上的边缘坐标（1279,719 之类）覆盖——复制到的是另一个点。

v1.2 起改成单击锁存：

- 鼠标在画面上按下左键的瞬间记下该点（独立线程每 4ms 读一次 `GetAsyncKeyState`，**不装全局钩子、不注入任何进程**）
- 之后无论鼠标移动到哪儿、隔多久，大号数字都是那个点，复制到的也是它
- 悬停位置放在底部小字里，瞄准时仍然有实时反馈
- 连点同一个位置不会反复弹提示；点悬浮窗本身不会被误锁


## 坐标是怎么算准的

不是估的。校准方法：用 `PrintWindow(hwnd, hdc, PW_RENDERFULLCONTENT)` 抓雷电窗口的真实像素，用 `adb exec-out screencap -p` 抓安卓原生截图，再随机采点做网格搜索，让两图对应位置的平均色差最小。

结论是：**雷电窗口的版式与分辨率无关**——窗口宽 = 画面宽，窗口高 = 画面高 + 51px（工具栏）。

```
scale = min((窗口宽 - 2) / 画面宽, (窗口高 - 52) / 画面高)
x0    = 窗口左 + (窗口宽 - 画面宽 * scale) / 2
y0    = 窗口顶 + 52 + (窗口高 - 52 - 画面高 * scale) / 2

x_guest = (mouse_x - x0) / scale + dx
y_guest = (mouse_y - y0) / scale + dy
```

六种分辨率逐一实测（尺寸取自窗口实测值，色差为公式预测与真实像素的平均差）：

| 画面 | 窗口 | 平均色差 |
|---|---|---|
| 960×540 | 960×591 | 2.8 |
| 1024×768（4:3） | 1024×819 | 2.4 |
| 1280×720 | 1280×771 | 4.1 |
| 1600×900 | 1600×951 | 1.4 |
| 1920×1080 | 1920×1131 | 1.0 |
| 2560×1440 | 2560×1491 | 1.0 |

色差 < 5 属于同一画面在缩放/抗锯齿下必然产生的量级，即映射正确。另外用 1920×1080 / 1600×900 / 1024×768 三种分辨率各取左上、中心、右下三个点位做了端到端测试，悬浮窗读数与目标坐标误差 0px。

> 早期版本假设「窗口比画面大时按 1:1 渲染、画面贴底」，这个假设只在默认窗口尺寸下刚好成立，把窗口拉大就会明显偏移。v1.1 起统一用上面的公式，缩放与全屏同样适用。


## 微调

首次运行会在同目录自动生成 `config.json`，原样长这样（可以直接复制，**JSON 里不能写注释**）：

```json
{
  "x": null,
  "y": null,
  "click_through": false,
  "dx": 0,
  "dy": 0,
  "scale": null,
  "border": 1,
  "toolbar": 52,
  "auto_resolution": true,
  "guest_w": 1280,
  "guest_h": 720,
  "lock_on_click": true,
  "auto_copy": false
}
```

各字段含义：

| 字段 | 默认值 | 说明 |
| --- | --- | --- |
| `x` / `y` | `null` | 启动位置。`null` = 光标所在屏幕的右上角；拖动窗口**不会**改写这两个值 |
| `click_through` | `false` | 鼠标穿透状态。也可以在右键菜单或 `Ctrl+Alt+F9` 里切（这两条路会写盘） |
| `dx` / `dy` | `0` | 读数整体偏移，单位是模拟器像素，用于个别版本差一两像素的情况 |
| `scale` | `null` | 强制缩放比；`null` = 自动按窗口尺寸算 |
| `border` | `1` | 画面左边界距窗口左边的像素 |
| `toolbar` | `52` | 顶部工具栏高度（含 1px 边框） |
| `auto_resolution` | `true` | 从 `vms\config` 读这个实例的分辨率；`false` 时用下面两个值 |
| `guest_w` / `guest_h` | `1280` / `720` | 兜底分辨率 |
| `lock_on_click` | `true` | 画面上单击即锁定该点；`false` = 退回纯实时跟随（v1.1 行为） |
| `auto_copy` | `false` | 锁定时顺便复制到剪贴板（穿透模式下省一次点击） |

改坏了不会出事：JSON 语法错（多一个逗号、抄进了 `//` 注释）时，启动会把原文件备份成 `config.json.bad`，底部显示「配置有错 · 未写盘」，并且**本次运行完全不写盘**——你的设置不会被默认值悄悄盖掉。改好之后重启即可恢复。

同理，如果 `Ctrl+Alt+F9` 被别的软件先占了（比如某些录屏、输入法），启动时会显示「热键被占 · 穿透已禁用」：这时穿透会被强制关掉，右键菜单里那一项也会标成不可用，因为一旦开启就再也点不到窗口。想用穿透就先腾出这个热键。

排查：设置环境变量 `LDCOORD_DEBUG=1` 再启动，会生成 `debug.log`，记录每次刷新时的鼠标位置、窗口矩形、缩放比和换算结果（每次启动会清空）。

标题行显示 `1280×720?`（带问号）表示没能在 `vms\config` 里匹配到这个实例，用的是兜底分辨率，读数可能不准——常见于实例被改名或配置文件读取失败。

## 已知限制

- 只识别雷电（`dnplayer.exe` / `dnmultiplayer.exe`）。换别的模拟器需要改 `is_ld_window()`
- 窗口被**非等比**拉伸时坐标会偏（雷电本身不允许这样拉）
- 已做 per-monitor DPI aware，多屏不同缩放比下是物理像素
- 左键用 4ms 轮询检测（不装钩子），实测按下与抬起间隔 5ms 也能锁住；代价是程序运行时把系统时钟精度提到 1ms（退出时还原）
- 只读取鼠标位置与左键状态，不装全局输入钩子、不注入进程、不修改模拟器、不联网
- `Ctrl+Alt+F9` 被别的程序占用时，穿透会被强制禁用并给出提示（否则窗口点不到、菜单也打不开，只能杀进程）

## FAQ

**Q：安卓开发者选项里的「指针位置」不是能显示坐标吗？**

在雷电 9.5.33（Android 9 AOSP，`user` 构建）上实测不行：`settings put global pointer_location 1` 能写进去，但 `dumpsys window` 里根本没有 `PointerLocation` 悬浮窗，也不会绘制坐标条；社区流传的「在 `vms` 目录放一个空的 `debug.txt`」偏方在这个版本上同样无效。更老的版本可能是有效的，新版雷电也许恢复了——如果你那边能显示，那就没必要用我这个。

**Q：为什么不直接读 `adb shell wm size`？**

能读，但那只告诉你分辨率，不告诉你**鼠标此刻在窗口的哪个像素上**。这个工具做的是窗口坐标 → 模拟器坐标的映射，两者互补。

**Q：为什么点一下才定住，不能一直跟着鼠标变？**

因为读坐标和移动鼠标抢同一个指针——要复制就得把鼠标移向悬浮窗，移动途中读数必然变化，复制到的就不是你想要的那个点了。所以 v1.2 起改成「单击锁存 + 悬停小字」：大号数字是被锁住的点，底部小字显示鼠标实时位置。不习惯的话把 `config.json` 里的 `lock_on_click` 改成 `false`，就回到 v1.1 的实时跟随。

## License

MIT，见 [LICENSE](LICENSE)。

---

## English

A zero-dependency Windows overlay that reports **in-emulator (guest) pixel coordinates** for LDPlayer (雷电模拟器) windows.

**Why:** LDPlayer's built-in macro editor only shows coordinates after you drag a macro button onto the screen, and Android's *Pointer location* developer option does not render on LDPlayer 9.5.33 (verified: no `PointerLocation` window shows up in `dumpsys window`).

**Highlights**

- **Click to pin**: the coordinates are captured the moment you press the left button on the game area, so walking the mouse over to the overlay no longer changes what you copy
- Hover position is still shown live in the small line at the bottom
- Shows guest coordinates directly — no manual toolbar-height subtraction
- Multi-instance aware: resolves resolution from `vms\config\leidianN.config` by window title
- Handles resized / fullscreen windows (proportional scale + letterboxing)
- Left-click copies `x,y`, right-click opens the menu
- Drag the overlay to move it (the move lasts for this run only and is not written back to `config.json`); at startup it sits in the top-right corner of the monitor under the cursor, or wherever `x`/`y` says
- Single file, standard library only (`ctypes` + Win32), no pywin32 / AHK / .NET
- Safe to hand-edit `config.json`: if the JSON is malformed it is copied to `config.json.bad`, the overlay says so in the bottom line, and nothing is written back during that run (your settings are never replaced by defaults)
- If `Ctrl+Alt+F9` is already taken by another app, click-through is force-disabled and flagged, instead of leaving you with a window you can neither click nor right-click

**Why pin instead of follow?** Reading a coordinate and moving the mouse fight over the same pointer: to copy you must move to the overlay, and on the way the reading turns into whatever edge pixel you crossed. From v1.2 the left button pins the point (a 4 ms `GetAsyncKeyState` poll on a worker thread — no global hook, nothing injected into any process); the live hover value moves to the small bottom line. Set `lock_on_click` to `false` in `config.json` to get the old v1.1 behaviour back.

**Quick start**

1. Install Python 3.8+ and enable *Add Python to PATH*
2. Run `start.bat`
3. Hover the mouse over the emulator's game area
4. Click the point you want — the numbers stop moving; click the overlay to copy that point

**Calibration** was derived empirically, not guessed: capture the window with `PrintWindow(PW_RENDERFULLCONTENT)`, capture the guest with `adb exec-out screencap`, then grid-search `(scale, x0, y0)` over sampled pixels to minimise mean colour difference.

The result is that LDPlayer's layout does not depend on the guest resolution at all: `window_width == guest_width` and `window_height == guest_height + 51`. The frame is letterboxed inside that area:

```
scale = min((W - 2) / gw, (H - 52) / gh)
x0    = win_left + (W - gw * scale) / 2
y0    = win_top + 52 + (H - 52 - gh * scale) / 2
```

Verified by pixel matching at 960×540, 1024×768 (4:3), 1280×720, 1600×900, 1920×1080 and 2560×1440 (mean colour difference 1.0–4.1, i.e. noise level), plus an end-to-end check at three resolutions × three points with 0 px error. Resized and fullscreen windows go through the same formula.

Run with `LDCOORD_DEBUG=1` to write `debug.log` with per-tick geometry. Tune `dx` / `dy` in `config.json` if you see a constant offset.

MIT licensed.
