# momoko MKO keyboard

娘のももこさん専用、M・K・O の3キーだけのキーボード。
「momoko」はこの3文字だけで打てる、という本人の気づきが発端。
普通のキーボードから3キーだけを切り取った「断片」として、
標準配列のスタッガーをそのまま再現した階段型アウトラインの基板。

rev 2: コントローラ用タブを廃止し、XIAO RP2040 を O キーの下
（裏面）に隠す構造に変更。上面から見たシルエットは純粋な
3キー階段型の断片になる。

## 設計概要

- キー中心座標（M原点、mm）: M (0, 0)、K (+9.525, +19.05)、O (+23.813, +38.10)。
  段が上がるごとの右ずれは M→K が 0.5u、K→O が 0.75u で、
  等間隔の斜めではないのが本物の断片らしいところ。
- 外形: 3キーの 19.05×19.05mm セルの和集合を外側へ 1.5mm 拡張した
  純階段型（タブなし）。基板外寸は約 45.9 × 60.2 mm、2層、厚さ1.6mm。
- コントローラ: Seeed XIAO RP2040 を O キーの真下、裏面に実装。
  長手方向は縦置きで、USB-C の口は O セル上辺（基板上端）に面一。
  実装はキャステレーションの面付けではなく、1×7 ピンヘッダ2列
  （2.54mmピッチ、列間隔15.24mm）を XIAO の穴と基板のスルーホール
  両方にはんだ付けし、基板裏面から約2.5mm浮かせる。
  理由は下の「Oスイッチの実装方式」を参照。
  裏面実装で USB を上に向けると、上面から見て D0–D6 列は右側、
  5V/GND/3V3/D10–D7 列は左側に来る（左右が反転する）。
- スイッチ: MX互換 ×3。M/K は Kailh MX ホットスワップソケットを
  裏面に実装（スイッチは上面から差す）。O のみスルーホールはんだ付け。
  ダイオードなし、各キー片側GND、もう片側をGPIO直結（内部プルアップ）。
- 配線: 信号線 0.4mm を表裏に手配線、GNDは両面ベタ（ゾーン充填済み）。
  KEY_K の表層縦配線だけ 0.25mm: XIAO左列パッドとOスイッチの
  ペグ穴の間を通るため、0.4mmでは銅クリアランス0.2mmと
  穴クリアランス0.25mmを両立できない。
- クルトヤード: Oスイッチは ±6.5mm に切り詰め、XIAO側は
  ヘッダ列2本のストリップのみ。モジュールがキーの下に重なる
  意図した構造なので、全面クルトヤードだと互いのパッド/穴に
  対して誤ったキープアウト主張になるため。
- **DRC検証済み**: 2026-12-14、KiCad 10.0.9（kicad-cli）で
  `--refill-zones --severity-all` 実行し、違反0・未接続0
  （`drc-report.txt`）。初回は46件（穴/エッジクリアランス、
  クルトヤード重なり、シルク、ライブラリ未登録）で、
  配線・シルク・クルトヤード定義の修正とプロジェクト内
  フットプリントライブラリ追加で解消した。

### Oスイッチの実装方式（なぜOだけソケットでないか）

ホットスワップソケットは裏面中央を占有するので、O の下に XIAO を
置く構造とは真っ向から競合する。選択肢は
(a) Oだけスルーホールはんだ付け、(b) 全部スルーホール、
(c) ソケットを残して XIAO をずらす、の3つ。
(c) は XIAO の幅17.8mmが O セル幅19.05mmに対してほぼ一杯で
ずらす余地がなく、シルエットも崩れる。(b) は軸交換の楽しみを
全部失う。よって (a) を採用し、M/K のホットスワップは維持した。

ただし O スイッチのピンは裏面に突き出るので、XIAO を裏面に
面付けするとピン接合部と干渉・短絡する。そこで XIAO は
ピンヘッダで約2.5mm浮かせ、接合部とのクリアランスを確保した。
O スイッチは5ピン（PCBマウント）推奨。ソケットがない分、
固定ペグで位置と強度を出す。

### 高さと足について

裏面の突出は、ヘッダ浮かせ約2.5mm＋XIAO基板＋USB-Cコネクタ
（XIAO の部品面が下向き）で合計およそ7mm。基板はそのままでは
平らに置けないので、ゴム足かスペーサーで高さを揃えること。
目安は高さ8mm程度のゴム足を M/K セルの角と O セル右辺などに貼る。
逆に、O 側（奥）の XIAO の厚みを後ろ足代わりにして手前だけ
低い足にすれば、キーボードらしい傾斜も付けられる。
上面のキーキャップ／スイッチのクリアランスには影響しない。

### 組み立て順序

1. M/K のホットスワップソケットを裏面にはんだ付け。
2. O スイッチを上面から差し、裏面でピンをはんだ付け。
   ピンの突き出しは XIAO との間に約2.5mmの隙間があるので
   通常通りでよいが、長すぎる場合は軽く切っておくと安心。
3. ピンヘッダ2列を XIAO の穴にはんだ付け（プラスチック部が
   XIAO の裏面側、つまりメイン基板と向き合う側に来る向き）。
4. ヘッダのピンをメイン基板のスルーホールに差し、裏面
   （XIAO と反対側、上面）から、または隙間から、はんだ付け。
   上面側のはんだがキーキャップやスイッチに当たらないよう、
   ピンの突き出しは短く切ること。
5. M/K スイッチとキーキャップを差す。O のキーキャップも付ける。
6. ゴム足を貼って高さを揃える。USB-C は基板上端から差す。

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
| MX互換キースイッチ | 3 | 5ピン（PCBマウント）推奨。特にOは5ピン必須に近い |
| キーキャップ M / K / O | 各1 | 既製セットから該当段のキャップを抜くのが確実（O=上段、K=ホーム段、M=下段用） |
| Kailh MX ホットスワップソケット (CPG151101S11) | 2 | M/K用、裏面に手はんだ |
| Seeed XIAO RP2040 | 1 | 裏面、Oキーの下 |
| ピンヘッダ 1×7（2.54mmピッチ） | 2 | XIAO浮かせ実装用。1×40を切って使う |
| ゴム足（高さ8mm程度） | 3〜4 | 裏面の突出に合わせて |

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

- `generate.py` — KiCadファイル生成スクリプト（S式テキストを計算で生成。
  フットプリントは .kicad_pcb に埋め込み済みで単体で開ける）
- `momoko-mko.kicad_pro` / `.kicad_sch` / `.kicad_pcb` — 生成後に
  KiCad 10.0.9 でゾーン再充填＋保存したもの（.kicad_pcb）
- `momoko.pretty/` + `fp-lib-table` — プロジェクト内フットプリント
  ライブラリ（generate.py が生成）
- `verify.py` — 生成物の検証（キー座標・純階段型外形・XIAOがOの下に
  収まること・パッド内包・ネット割り当て・配線クリアランス。
  生成直後とKiCad保存後の両形式に対応）
- `preview.png` — 上面／裏面の2面プレビュー（PIL描画）
- `pcb-3d-top.png` / `pcb-3d-bottom.png` — KiCad 3Dレンダー（表/裏）
- `pcb-layers.png` — KiCad出力のレイヤ別表示（F.Cu/B.Cu/シルク/マスク/外形）
- `layers-svg/` — レイヤ別SVG（KiCad出力）
- `wiring-diagram.png` — KiCad回路図出力
  （`wiring-diagram-pil-fallback.png` は旧PIL描画版）
- `gerbers/` + `momoko-mko-gerbers.zip` — JLCPCB発注用ガーバー＋ドリル
- `drc-report.txt` — KiCad DRCレポート（違反0）

再生成: `python3 generate.py && python3 verify.py` の後、KiCadで
ゾーン再充填＋DRC:
`kicad-cli pcb drc --refill-zones --save-board --severity-all -o drc-report.txt momoko-mko.kicad_pcb`
（このVMのKiCad CLI: `~/workspace/tools/kicad/squashfs-root/usr/bin/kicad-cli`、
AppImageは `~/workspace/tools/kicad/kicad-10.0.9-x86_64.AppImage`。
squashfs-root が消えていたら `--appimage-extract` で再展開）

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
- MXスイッチのピン位置: ピン1 (+2.54, -5.08)、ピン2 (-3.81, -2.54)
  （KiCad座標）。ホットスワップソケットのソケット穴位置と同一。

**未確認（発注前に実物で要確認）:**

- XIAO のパッド列の長手方向オフセット。列間隔15.24mmとピッチ2.54mmは
  文書で確認できたが、USB端から最初のパッド中心までの距離は確認できなかった。
  本設計では「パッド列が21mmの長さ方向中央にある」（USB端から2.88mm）と仮定している。
  実物の XIAO RP2040 で測るか、Seeed公式のKiCadフットプリントと照合してから発注すること。
  rev 2 では基板側をスルーホール（φ0.9）にしたので、ずれが大きいと
  ヘッダピンが入らない。ここは特に要確認。
- XIAO のキャステレーション穴にピンヘッダが通ること自体は一般的な
  使い方だが、穴径の実測はしていない。
- DRCは KiCad 10.0.9 で確認済み（上記）。ただし3Dモデルは
  フットプリントに紐付けていないので、3Dレンダーは素基板のみ。
  スイッチ/XIAO実物との干渉は寸法計算ベースの確認にとどまる。
