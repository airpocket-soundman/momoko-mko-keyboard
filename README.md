# momoko MKO keyboard

娘のももこさん専用、M・K・O の3キーだけのキーボード。
「momoko」はこの3文字だけで打てる、という本人の気づきが発端。
普通のキーボードから3キーだけを切り取った「断片」として、
標準配列のスタッガーをそのまま再現した階段型アウトラインの基板。

**完成品（2026-12-31）**: XIAO RP2040、赤軸スイッチ、裏面LED、3DプリントのケースとM/K/Oキーキャップで組み立て、キー入力とLEDの光り方、設定ページでの変更を確認済み。

| 部品 | 基板表 | 基板裏 |
|---|---|---|
| ![部品](docs/img/parts.jpg) | ![基板表](docs/img/board-front.jpg) | ![基板裏](docs/img/board-back.jpg) |

**現在の設計は rev 5。** rev 4b の基板が手元にある場合は
「[rev 4b の基板を組み立てる](#rev-4b-の基板を組み立てる)」を参照。

基板の外観と回路図（KiCadから出力）:

| 基板表（3D） | 基板裏（3D） | 回路図 |
|---|---|---|
| ![基板表](docs/img/pcb-3d-top.png) | ![基板裏](docs/img/pcb-3d-bottom.png) | ![回路図](docs/img/schematic.png) |

| 表 | 裏 |
|---|---|
| ![表](pcb-3d-top.png) | ![裏](pcb-3d-bottom.png) |

## rev 5 の変更点

| 項目 | rev 4b | rev 5 |
|---|---|---|
| XIAO のヘッダ穴 | 列間隔 17.8mm（誤り。モジュールの幅） | 列間隔 15.24mm、φ1.0 |
| XIAO の取り付け | 面付け／ヘッダ両対応 | ピンヘッダ専用 |
| LED の位置 | スイッチの端子側（誤り） | スイッチのLED窓の下（端子の反対側） |
| LED の電源 | 5V 直結 | ダイオード D4 で約4.2Vに下げる |
| K-O 間のネジ穴 | ネジの頭が当たる | 頭 φ3.8mm まで表裏とも当たらない |
| コントローラ | XIAO RP2040 | RP2040 / nRF52840 / ESP32S3 |
| Bluetooth・電池 | なし | nRF52840 / ESP32S3 で対応 |

ピン割り当ては rev 4b と同じなので、ファームウェアは共通。

## コントローラの選び方

| | USB | Bluetooth | LiPo充電 | 備考 |
|---|---|---|---|---|
| XIAO nRF52840 | ○ | ○ | ○（標準 約50mA） | **電池で使うならこれを推奨** |
| XIAO ESP32S3 | ○ | △ | ○（約100mAとの情報が多い） | 付属の外付けアンテナが必要 |
| XIAO RP2040 | ○ | × | × | **LiPo をつながないこと** |

- ESP32S3 の △: CircuitPython で、つながらない／再起動後にペアリングが
  外れるという報告がある
  （[#9430](https://github.com/adafruit/circuitpython/issues/9430)、
  [#10739](https://github.com/adafruit/circuitpython/issues/10739)）。
- nRF52840 のアンテナの下になる部分は、両面とも銅箔を抜いてある。
  この近くに電池や金属を置かない。

## ピン割り当て

| 用途 | XIAOピン | ネット名 |
|---|---|---|
| M（SW1） | D0 | KEY_M |
| K（SW2） | D1 | KEY_K |
| O（SW3） | D2 | KEY_O |
| LEDデータ（D1→D2→D3 = M→K→O） | D3 | LED_DATA / LED_MK / LED_KO |
| LED電源（D4 経由） | 5V | LED_PWR → LED_VDD |

各キーは片側GND、もう片側GPIO直結（内部プルアップ、ダイオードなし）。
電池の端子はヘッダに出ていない。XIAO 裏面の BAT パッドを使う。

## 部品表 (BOM)

| 部品 | 数量 | 備考 |
|---|---|---|
| MX互換キースイッチ | 3 | 5ピン推奨。想定は Gateron Red |
| キーキャップ M / K / O | 各1 | LEDを使うなら透過タイプ |
| Seeed XIAO | 1 | 上の表から選ぶ |
| 1×7ピンヘッダ（2.54mm） | 2 | |
| ゴム足 | 3〜4 | 裏の出っ張り（約7mm）より高いもの |
| M2ネジ | 2 | 頭 φ3.8mm 以下 |
| SK6812MINI-E（LCSC C5149201） | 3 | 任意。D1=M / D2=K / D3=O |
| 100nF 50V X7R、1206（3.2×1.6mm） | 3 | 任意。C1〜C3。手はんだ用の長めのパッド |
| 1N4148W（SOD-123） | 1 | LEDを使うなら必須。D4 |
| LiPo 3.7V（保護基板付き） | 1 | 任意 |
| 3ピン スライドスイッチ（2.54mmピッチ） | 1 | 任意。SW4 |

### コンデンサのサイズ違い（1206版 / 0603版）

違いは C1〜C3 のサイズと、それに伴う配線だけ。回路、寸法、
ファームウェアは同じ。

| 版 | C1〜C3 | 場所 | 発注用データ |
|---|---|---|---|
| **1206版（標準）** | 3.2×1.6mm。手はんだ向き | このフォルダ | `momoko-mko-gerbers.zip` |
| 0603版 | 1.6×0.8mm | `variants/cap-0603/` | `variants/cap-0603/momoko-mko-gerbers-cap0603.zip` |

コンデンサは、発注した版と同じサイズを買うこと。

## 組み立て

1. LEDを使う場合は、最初に裏面へ LED、C1〜C3、D4 を付ける。
   LEDは**角が斜めに切れたリード（GND）を白い点の側**に向け、
   光る面を基板の穴に入れる。D4 は帯の印を白い太線に合わせる。
2. ピンヘッダを裏面から挿し、上面ではんだ付けして、上面に出たピンを
   短く切る。Oスイッチの本体が近いので、**必ずスイッチより先**に行う。
3. スイッチ3個を付ける。O のピンは裏面で短く切り、カプトンテープを貼る。
4. 電池を使う場合は、先に XIAO の BAT パッドへ線を付ける（次の章）。
5. XIAO を部品面が外側、USB が基板の上端側になるように載せて
   はんだ付けする。ピン名は裏面のシルクに合わせる。
6. テスターで 5V–GND、3V3–GND がショートしていないことを確認する。
7. キーキャップとゴム足を付ける。

## 電池（nRF52840 / ESP32S3 のみ）

### つなぎ方

- **直結（基本）**: 黒を BAT−、赤を BAT+ へはんだ付けする。
- **電源スイッチ経由（任意）**: 電池の黒を `B-`、赤を `B+` へ。
  `X-` と `X+` から XIAO の BAT−／BAT+ へ配線し、SW4 にスライドスイッチを
  付ける。充電するときもスイッチは ON にする。

LED は USB 給電のときだけ光る（電池では XIAO の 5V ピンに電圧が出ない）。

### M5StickC / StickC Plus から外した電池を使う場合

線は黒1本、赤2本。赤は**2本とも電池の＋**と考えられる。
StickC Plus の回路図で電池の接続は VBAT_Li_Ion と GND だけで、充電ICの
温度検出ピン（TS）は GND に直結されている。分解報告でも赤は2本とも
VBATT とされている。実物では必ずテスターで確認する。

1. 黒–赤①、黒–赤② がどちらも約3.0〜4.2Vで同じ、赤①–赤② がほぼ0V。
   違っていたら使わない。
2. 赤は1本だけ使う。**余った赤にも電圧が出ている**ので先端を絶縁する。
   `NC` の穴はどこにもつながっていないので、線の固定に使える。

### 安全上の注意

- ＋−を逆につながない。はんだ付けは USB を抜き、線を1本ずつ行う。
- 電池をスイッチのピンやはんだの上に直接置かない。ピンを短く切り、
  硬い絶縁板をはさむ。穴があくと発火する。
- 0.35Wh（約95mAh）の電池には ESP32S3 の充電電流は大きめ。
  nRF52840 か、0.444Wh（120mAh）の電池を使う。
- 膨らみ、傷、へこみのある電池は使わない。充電中は目を離さない。

## ファームウェア

`firmware/` の PlatformIO プロジェクト。XIAO RP2040 / nRF52840 / ESP32S3 で共通。

- パソコンと USB でつながっていれば USB へ、そうでなければ Bluetooth へ
  キーを送る（RP2040 は USB のみ）。
- Bluetooth は3チャンネル（M=1、K=2、O=3）。相手には
  `MKO keyboard 1`〜`3` と見える。
- 電池で10分使わないとスリープする。キーを押すと起きる。

| 操作 | はたらき |
|---|---|
| K を2秒長押し → M / K / O | チャンネルを切り替える |
| M+O を3秒長押し | 今のチャンネルでペアリング。M / K / O で変更、もう一度 M+O でやめる |
| M+K を3秒長押し（USB のとき） | 設定ページの入った `MKO` ドライブを10分間出す |
| m-o-m-o-k-o と打つ（USB のとき） | 花が咲いて散るように光る |

キーの LED は USB のときだけ光る。電池のときは XIAO 上の LED が、
光る回数でチャンネルの番号を知らせる。

### 設定ページ

`MKO` ドライブの `settings.html` を、パソコンの Chrome か Edge で開いて
「キーボードに接続」を押す。光り方14種類と色、明るさ、キーの文字、
Bluetooth の登録などを変えられる。ページはどこにコピーしても使える。
通信の内容は [firmware/API.md](firmware/API.md)。

### 書き込み

`firmware/release/` にビルド済みのファイルがある。

- **nRF52840** (`mko-nrf52840.uf2`): USB でつなぎ、リセットボタンを素早く2回
  押す。出てきた `XIAO-` で始まるドライブにファイルをコピーする。
- **RP2040** (`mko-rp2040.uf2`): BOOT ボタンを押しながら USB につなぐ。
  出てきた `RPI-RP2` ドライブにファイルをコピーする。
- **ESP32S3** (`mko-esp32s3.bin`): BOOT ボタンを押しながら USB につなぐ。
  Chrome か Edge で [esptool-js](https://espressif.github.io/esptool-js/) を開き、
  アドレス `0x0` に書き込む。終わったら USB を挿し直す。
  保存した設定と Bluetooth の登録は消える。

BOOT とリセットのボタンは XIAO 本体の部品面にある。

自分でビルドするときは [PlatformIO](https://platformio.org/) を入れ、`firmware/` で
次を実行する。

```
pio run                          # 3機種すべて
python tools/release.py          # release/ を作り直す
pio run -e esp32s3 -t upload     # 直接書き込む
```

`settings/settings.html` の光り方の計算を変えたら `node tools/golden.mjs` を
実行する。ファームウェアと計算が違うと、ビルドがエラーになる。

**確認できている範囲**: 3機種ともビルドまで。光り方や操作の判定は、
ESP32S3 と RP2040 のビルド時に自動テストしている（nRF52840 も同じコード）。
RP2040版は実機でキー入力・LED・設定ページを確認済み（2026-12-31）。nRF52840 / ESP32S3版は実機未確認。

`firmware/code.py` は、以前の CircuitPython 版（チャンネルと設定ページなし）。

## 基板の寸法

- キー中心（M原点、mm、上が+）: M (0, 0)、K (9.525, 19.05)、
  O (23.813, 38.10)。右ずれは M→K が 0.5u、K→O が 0.75u。
- 外形: 3キーのセルを 1.5mm 広げた階段型。約 45.9 × 60.2mm、2層、1.6mm厚。
- LED: スイッチ中心の南 5.08mm、光穴 3.48 × 3.08mm。
- 取付穴: φ2.2 が2か所、(4.7625, 9.525) と (18.54, 25.6)。
- Oスイッチ本体とヘッダ穴の縁の間は約0.1mm。そのためヘッダのパッドを
  外側へずらしてある。

## ファイル

- `generate.py` — KiCad ファイルとフットプリントを生成
- `route.py` — 自動配線。結果を `routes.json` に書く（numpy と scipy が必要）
- `verify.py` — データシートの寸法と基板を照合（DRC では見つからない間違い用）
- `momoko-mko.kicad_*`、`momoko.pretty/`、`fp-lib-table` — KiCad プロジェクト
- `gerbers/`、`momoko-mko-gerbers.zip` — 発注用データ
- `wiring-diagram.svg`、`layers-svg/`、`pcb-3d-*.png` — 回路図と基板の画像
- `drc-report.txt` — DRC と回路図照合の結果
- `render_views.py` — 旧 rev 用の描画スクリプト。rev 4 以降では動かない

作り直す手順:

```
python route.py        # 配置を変えたときだけ
python generate.py
kicad-cli pcb drc --refill-zones --save-board --severity-all --schematic-parity -o drc-report.txt momoko-mko.kicad_pcb
python verify.py
```

検証結果（2026-12-23、KiCad 10.0.6）: DRC 違反0、未接続0、回路図との不一致0。
完成品を組み立てて動作確認済み（2026-12-31）。

## rev 4b の基板を組み立てる

rev 4b には次の問題があるが、キーボードとしては使える見込み。

- **ヘッダ穴の間隔が 17.8mm** で、普通には XIAO を挿せない。次のどちらかで
  付ける。
  - 面付け: O のLED（D3）は付けない。Oスイッチのピンを裏面ぎりぎりで切り、
    カプトンテープで**必ず**絶縁してから、XIAO を裏面に直接はんだ付けする。
  - ピンを立てる: 穴にピン（入らなければ φ0.5〜0.6mm の線）を立て、
    XIAO 側面の切り欠きにはんだ付けする。スイッチより先にピンを付ける。
- **LED がスイッチの窓と反対側**にあり、光ってもかなり暗いはず。
- **K-O 間のネジ穴**は頭が当たるので使わない。

rev 4b の設計データは git の `d7d972c` にある。

## 寸法と情報の出典

- XIAO の寸法: [Seeed XIAO Series Package and PCB Design](https://cdn.answeroverflow.com/1417024740807278753/Seeed-Studio-XIAO-Series-Package-and-PCB-Design.pdf)
  （ESP32S3 は未掲載。外形は [Seeed Wiki](https://wiki.seeedstudio.com/xiao_esp32s3_getting_started/) で同じ 21 × 17.8mm）
- SK6812MINI-E: [OPSCO データシート](https://cdn-shop.adafruit.com/product-files/4960/4960_SK6812MINI-E_REV02_EN.pdf)
  （入力HIGHは電源電圧の0.7倍以上。5V では 3.5V 必要で、XIAO の 3.3V では不足）
- MX スイッチのピンとLEDの位置: [MX_Alps_Hybrid](https://raw.githubusercontent.com/ai03-2725/MX_Alps_Hybrid/master/MX_Only.pretty/MXOnly-1U.kicad_mod)
- M5StickC Plus: [回路図](https://m5stack-doc.oss-cn-shenzhen.aliyuncs.com/669/k016-p-StickC-Plus-sche.pdf)、
  [分解報告](https://community.m5stack.com/topic/2735/help-to-upgrade-battery-without-any-accessory-for-rgbw-lamp-project)
