# momoko MKO keyboard

娘のももこさん専用、M・K・O の3キーだけのキーボード。
「momoko」はこの3文字だけで打てる、という本人の気づきが発端。
普通のキーボードから3キーだけを切り取った「断片」として、
標準配列のスタッガーをそのまま再現した階段型アウトラインの基板。

## 設計概要

- キー中心座標（M原点、mm）: M (0, 0)、K (+9.525, +19.05)、O (+23.813, +38.10)。
  段が上がるごとの右ずれは M→K が 0.5u、K→O が 0.75u で、
  等間隔の斜めではないのが本物の断片らしいところ。
- 外形: 3キーの 19.05×19.05mm セルの和集合＋O段左側のコントローラ用タブを、
  外側へ 2.5mm 拡張した階段型。基板外寸は約 52.3 × 62.2 mm、2層、厚さ1.6mm。
- コントローラ: Seeed XIAO RP2040 をタブ上面にキャステレーション実装。
  USB-C は左辺に面一で外向き。
- スイッチ: MX互換 ×3、Kailh MX ホットスワップソケットを裏面に実装
  （スイッチは上面から差す）。ダイオードなし、各キー片側GND、
  もう片側をGPIO直結（内部プルアップ）。
- 配線: 信号線は裏面 0.4mm、GNDは両面ベタ（ゾーン）。
  **KiCadで開いたら `B` キーでゾーンを再充填すること**（ファイル内は未充填）。

## ピン割り当て

| キー | スイッチ | XIAOピン | RP2040 GPIO | ネット名 |
|---|---|---|---|---|
| M | SW1 | D0 | GPIO26 | KEY_M |
| K | SW2 | D1 | GPIO27 | KEY_K |
| O | SW3 | D2 | GPIO28 | KEY_O |
| — | — | GND | — | GND |

## 部品表 (BOM)

| 部品 | 数量 | 備考 |
|---|---|---|
| MX互換キースイッチ | 3 | 5ピン（PCBマウント）推奨。3ピンでも可 |
| キーキャップ M / K / O | 各1 | 既製セットから該当段のキャップを抜くのが確実（O=上段、K=ホーム段、M=下段用） |
| Kailh MX ホットスワップソケット (CPG151101S11) | 3 | 裏面に手はんだ |
| Seeed XIAO RP2040 | 1 | キャステレーションで上面に手はんだ |

## ファームウェア

CircuitPython + adafruit_hid が最短。D0/D1/D2 を内部プルアップ付き入力にして、
押下（LOW）で Keycode.M / K / O を送る。

```python
import board, digitalio, usb_hid
from adafruit_hid.keyboard import Keyboard
from adafruit_hid.keycode import Keycode

kbd = Keyboard(usb_hid.devices)
pins = []
for pin, code in ((board.D0, Keycode.M),
                  (board.D1, Keycode.K),
                  (board.D2, Keycode.O)):
    io = digitalio.DigitalInOut(pin)
    io.direction = digitalio.Direction.INPUT
    io.pull = digitalio.Pull.UP
    pins.append((io, code, True))

while True:
    pins = [(io, code, io.value) if io.value != was else (io, code, was)
            for io, code, was in pins]
    # 実装時はチャタリング対策に数msのデバウンスを入れること。
    # 押下で kbd.press(code)、離して kbd.release(code)。
```

遊びの案: M→O→M→O→K→O の正しい順で打てたら「momoko!」と一括入力、
長押しマクロなど（QMK/Vial でも可）。

## ファイル

- `generate.py` — KiCadファイル生成スクリプト（このVMにKiCadバイナリがないため、
  S式テキストを計算で生成。フットプリントは .kicad_pcb に埋め込み済みで単体で開ける）
- `momoko-mko.kicad_pro` / `.kicad_sch` / `.kicad_pcb` — KiCad 8形式
- `verify.py` — 生成物の検証（キー座標・外形閉路・パッド内包・ネット割り当て）
- `preview.png` — 配置プレビュー

再生成: `python3 generate.py && python3 verify.py`

## 寸法の出典と未確認事項

確認できたもの:

- XIAO RP2040: 外形 21 × 17.8mm、キャステレーションパッド14個、
  パッド列間隔 15.24mm（0.6インチ）、USBを上にしたとき左列 D0–D6、
  右列 5V, GND, 3V3, D10, D9, D8, D7。D0–D10 と GPIO の対応
  （D0=GPIO26, D1=GPIO27, D2=GPIO28 など）。
  出典: https://deepbluembedded.com/xiao-rp2040-pinout-datasheet-schematic/
  および https://solderhub.com/articles/xiao-rp2040-pinout-guide
- Kailh MX ホットスワップソケット: SMDパッド 2.55×2.5mm が
  (6.29, -5.08) と (-7.56, -2.54)、中心穴 φ3.9878、
  固定ペグ穴 φ1.7018 が (±5.08, 0)、ソケット穴 φ3.0 が
  (2.54, -5.08) と (-3.81, -2.54)（KiCad座標、スイッチ中心原点）。
  出典: https://deepwiki.com/daprice/keyswitches.pretty/2.2-hot-swap-socket-mount-(mx)
  （daprice/keyswitches.pretty の Kailh_socket_MX フットプリント）

**未確認（発注前に実物で要確認）:**

- XIAO のパッド列の長手方向オフセット。列間隔15.24mmとピッチ2.54mmは
  文書で確認できたが、USB端から最初のパッド中心までの距離は確認できなかった。
  本設計では「パッド列が21mmの長さ方向中央にある」（USB端から2.88mm）と仮定している。
  実物の XIAO RP2040 で測るか、Seeed公式のKiCadフットプリントと照合してから発注すること。
- XIAO用SMDパッド寸法（1.6×2.6mm）はキャステレーション手はんだ向けの一般的な値で、
  Seeed公式フットプリントそのものではない。
- 生成ファイルは KiCad 実機で開いてDRCを回していない（このVMにKiCadがない）。
  発注前に KiCad で開き、ゾーン再充填（`B`）とDRC確認をすること。
