# 設定 API（USB シリアル）

1行に1つの JSON を送ると、1行の JSON が返る（UTF-8、改行 `\n`、1行 1500 バイトまで）。
USB でつながっている間だけ動く。`id` を付けると、同じ `id` が返事に入る。

```
> {"id":1,"cmd":"hello"}
< {"id":1,"device":"mko","board":"XIAO ESP32S3","firmware":"1.0.0","api":1,"ble":true,"ok":true}
```

失敗したときは `{"ok":false,"error":"..."}`。

| cmd | 引数 | はたらき |
|---|---|---|
| `hello` | | 機種と版 |
| `get` | | 今の設定を `settings` で返す |
| `set` | `settings` | 送った項目だけ変える。すぐ反映、まだ保存しない |
| `save` | | 今の設定を保存する |
| `revert` | | 保存してある設定に戻す |
| `defaults` | | 初期設定にする（まだ保存しない） |
| `resetLook` | `kind` | その光り方だけ初期設定にする |
| `light` | `colours`, `ms` | 指定の3色を一時的に光らせる（最長60秒） |
| `status` | | Bluetooth の状態 |
| `select` | `channel` | チャンネルを切り替える（0〜2） |
| `pair` | `channel` | ペアリングを始める |
| `cancelPair` | | ペアリングをやめる |
| `forget` | `channel` | 登録を消す |

ペアリングできたときは `{"event":"paired","channel":0}` が届く。

## settings の中身

| 項目 | 値 |
|---|---|
| `kind` | 光り方の番号 0〜13（下の表） |
| `maxBrightness` | 最大の明るさ 5〜100（%） |
| `party` | 「momoko」と打ったとき 0=なし、1=花、2=にじいろ |
| `keys` | M, K, O の順に `{"usage":HIDコード,"mod":修飾キー}` |
| `names` | チャンネルの名前（31バイトまで） |
| `selectHold`, `pairHold` | 長押しの時間 1000〜10000（ms） |
| `sleepMin` | スリープまでの分 1〜120 |
| `looks` | 光り方ごとの設定。変えないものは `null` |

`looks` の1つ: `colours`（`"#rrggbb"` を3つ）、`cycle`（打つたびに色を変える）、
`brightness`（最大の明るさに対する %）、`fade`（ms）、`period`（ms）。

光り方: 0 タッチカラー、1 いつもの色、2 しんこきゅう、3 にじいろ、4 いろめぐり、
5 じわっと、6 フラッシュ、7 みんなで光る、8 いろがわり、9 なみもん、
10 はねかえる波、11 ほたる、12 おまつり、13 おやすみ。

## Python の例

```python
import json, serial          # pip install pyserial

with serial.Serial("COM5", 115200, timeout=2) as port:
    def call(**command):
        port.write((json.dumps(command) + "\n").encode())
        return json.loads(port.readline())

    print(call(cmd="hello"))
    print(call(cmd="light", colours=["#ff0000", "#00ff00", "#0000ff"], ms=3000))
```
