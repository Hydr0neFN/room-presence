[English](README.md) · **繁體中文**

# 我現在在房間的哪個角落

`sensor.yui_room_zone` 是一個 Home Assistant 感測器，告訴你我人在套房的哪裡：kitchen、work desk、PC desk、bed、bathroom、home（在家但位置不明）或 away。負責聽的是幾塊本來就另有工作的 ESP32 板子（燈條、桌上面板、燈控、電表讀取器），外加一台 Raspberry Pi。它們收我手機的藍牙，也看我的身體怎麼干擾它們的 WiFi。

出乎意料的是：把 WiFi 特徵加進手機藍牙指紋，比對反而變差，從 0.82 掉到 0.48。現在 WiFi 資料改餵給一個有記憶的小型追蹤器。

![分區準確率：只用 BLE 0.82，BLE 加 WiFi 特徵 0.62 與 0.48；重跑紀錄裡新追蹤器 0.95，舊分類器 0.61](docs/img/zone-accuracy.png)

左圖是 2026-10-28 用 85 筆人工標註做的 leave-one-visit-out；右圖是拿 11-03 到 11-13 的紀錄重跑，兩張不能互比。原始標註不在這個 repo 裡，數字出自筆記和 commit 訊息，clone 下來沒辦法重跑。

## 誰在聽

| 節點 | 本業 | 送出什麼 |
|---|---|---|
| `pcdesk` | PC 桌下的燈條控制器（[lightbar2mqtt](https://github.com/Hydr0neFN/lightbar2mqtt)，ESP32-C3） | 手機 RSSI、WiFi CSI |
| `cyd` | PC 桌上的 [NLDeskCYD](https://github.com/Hydr0neFN/NLDeskCYD) 觸控面板 | 手機 RSSI、WiFi CSI |
| `workdesk` | 工作台的 [LightController](https://github.com/Hydr0neFN/LightController)（ESP32-C3） | 手機 RSSI、WiFi CSI |
| `kitchen` | 電表旁的 [powermon](https://github.com/Hydr0neFN/powermon)（ESP32-C3） | 手機 RSSI、WiFi CSI |
| `nlpi` | 床下的 Raspberry Pi | 只有手機 RSSI |
| kitchenradar、neopixel | ESPHome D1 mini | WiFi 連線 RSSI；kitchenradar 另外有人體雷達 |
| PC | 我坐著用的那台電腦 | 閒置時間與鎖定狀態，每 10 秒一次 |

房間是一個長方形：一端是廚房和門口，另一端是窗戶和床，PC 桌和工作台在靠床那端隔著房間相對。錨點擺的位置很吃虧。`pcdesk` 塞在後方角落、緊鄰延長線，我一坐下身體就把它擋住。`nlpi` 躺在金屬暖氣片前的地板上，旁邊是 2.4 GHz 的 AP。所以「訊號最強的錨點勝出」在這裡行不通。

## 分區怎麼決定

由上往下比對，第一個符合的就算數：

```mermaid
flowchart LR
  E["4 塊 ESP32 錨點<br>手機 RSSI + CSI"] --> M[("MQTT")]
  P["Pi<br>手機 RSSI"] --> M
  M --> T["Pi 上的追蹤器"]
  M --> F["指紋比對"]
  T --> H["HA 裡的規則"]
  F --> H
  R["廚房雷達<br>PC 閒置時間"] --> H
  H --> Z["yui_room_zone"]
```

| 順位 | 條件 | 結果 |
|---|---|---|
| 1 | PC 沒鎖、閒置未滿 60 秒 | pc_desk |
| 2 | 手機不在家 | away |
| 3 | 剛才在 PC 前、PC 沒鎖、閒置未滿 5 分鐘、雷達沒反應 | pc_desk（發呆不算離開） |
| 4 | 廚房雷達偵測到人 | kitchen，超過設定距離則是 bathroom |
| 5 | 沒有任何錨點聽得到手機 | home |
| 6 | 追蹤器的答案夠新、信心夠高 | 照追蹤器 |
| 7 | 半夜、在家、PC 和雷達都沒動靜、手機訊號穩定 | bed |
| 8 | 以上皆非 | 最接近的 BLE 指紋 |

第 6 和第 8 列背後的兩個估計器：

- **追蹤器**（`nlpi/presence-track`）：拿手機與手錶的 RSSI 加上 CSI 的 motion、still 做 Gaussian naive Bayes，用 7 天的規則標籤訓練，後面接一個隱藏式馬可夫濾波。沒看到兩個以上節點同時出現走動造成的突波，濾波器就傾向讓我留在原地。新的區域要信心到 0.7，或連續領先 2 分鐘，才會取代舊的。
- **指紋比對**（備援）：我在某一區站著或坐著，`calibrate.py --zone <z>` 把每個節點的手機 RSSI 中位數存下來，HA 挑最接近的。`cyd` 和 `pcdesk` 權重是兩倍，`nlpi` 不算。WiFi 特徵可以用 `rp_feat_weight_db` 加進來，目前是 0（關閉）。

`input_boolean.rp_csi_lead` 可以把追蹤器整個關掉，只留指紋那條路。這串規則有一個例外：半夜如果追蹤器以 0.7 以上的信心判定在床上，就算收不到手機訊號也不會改判 home，因為手機插著充電時常常好幾分鐘收不到。

## 校正

```bash
python calibrate.py --zone pc_desk   # 另有 kitchen、work_desk、bed、bathroom；每區 60 秒
python calibrate.py --show
```

broker 位址寫在 `connect()` 裡，密碼讀 `pc-idle/mqtt-pass.local`（不在 repo 裡）。手機照平常的方式帶著，房裡其他人別亂動。移動錨點、換韌體或載入 IRK 之後，所有區域重做一次；節點剛重開要等 5 分鐘，靜止過濾器才準。

## 開發途中查到的問題

- **人坐在 PC 前，系統說在廚房。** 10 月 28 日，1800 W 的負載加上廚房的燈蓋過了其他證據。現在耗電和燈只有在雷達前 2 分鐘內看到人時才算數。拿舊紀錄重跑，判成 kitchen 的列數從 603 降到 486。
- **我坐著不動，分區卻大約每 45 秒跳一次。** 每個 tick 都單獨判斷，指紋是舊的，CSI 又只拿進房一次的資料校正。追蹤器就是為此寫的。加入它的那個 commit 記載：同一段重跑紀錄，每小時換區 3.8 次。
- **桌下兩台 MacBook 和一台 iPad 整天在廣播。** 過濾器會丟掉訊號 5 分鐘內變動不超過 6 dB 的位址。手機放著不動看起來也一樣，這是要載入手機 IRK 的理由之一。
- **手錶在家多半躺在桌上**，所以指紋比對不用它分區。追蹤器倒是把它的 RSSI 當成其中一個特徵。

## 訊號

- **WiFi CSI**：每塊 ESP32 以 25 Hz 對 gateway 發 ping，讀回覆裡每個子載波的通道振幅，把 1 秒的摘要以大約每秒兩次發到 `presence/<node>/csi`。AP 端不用加任何東西。
- **BLE**：每個錨點每 3 秒把手機的 RSSI 發到 `presence/<node>/apple`。載入手機的 IRK 之後，就算私有位址一直換也認得出是同一支手機（[IRK 怎麼拿](docs/home-assistant.zh-TW.md)）。沒有 IRK 時，改用訊號最強、又不是靜止裝置的 Apple 廣播，訪客和鄰居也會算進去。

## 限制

- CSI 和連線 RSSI 只看得到動作。坐著幾分鐘不動，它們會以為房間沒人；這種情況靠手機和 PC 閒置時間撐著。
- BLE RSSI 會因為口袋位置和身體遮擋擺盪 5 到 10 dB。在分區交界處跳來跳去是預期中的事。
- 錨點和其他裝置共用 2.4 GHz。WiFi 開始不穩時，先對最沒用的節點下 `csi_off`。
- 自動化預設是關的（`input_boolean.room_presence_automations`）。打開之後，燈條和工作台的規則才會動作。
- 分不出第二個人，也判斷不了方向；認人全靠手機。
- 整套是照著一個房間、一個人做的。做法可以參考，但整套照搬到你家是跑不起來的。

## 不用硬體就能跑的部分

濾波器、追蹤器、標籤規則和 CSI 的測試，在筆電上就能跑：

```bash
python nlpi/presence-track/test_tracker.py
python nlpi/test_stationary.py
python nlpi/test_zone_log.py
python tools/test_weak_labels.py
python nlpi/presence-csi/test_csi.py
```

## 東西放在哪

- `csi/` 韌體端的 CSI 模組，所有 ESP32 錨點共用。其他 repo 要加的 BLE、CSI hook，做成 `*.patch`、`*.diff`，放在根目錄和 `lc-port/`。
- `ha/room_presence.yaml` Home Assistant 套件：上面那串規則、指紋比對和自動化。
- `nlpi/` Pi 上的服務：BLE 掃描、追蹤器、校正、標註網站、分區與電力紀錄。
- `pc-idle/` PC 閒置時間發佈程式。`tools/` 編譯、OTA 與評估腳本。`calibrate.py` 從 PC 做指紋校正。

延伸閱讀：[維運、回復與 bring-up 紀錄](docs/operations.zh-TW.md) · [韌體與節點](docs/firmware.zh-TW.md) · [Home Assistant 與資料紀錄](docs/home-assistant.zh-TW.md) · [既有做法](docs/prior-art.zh-TW.md)

這裡公開的偵測程式最後一次改動是 2026-11-14。家裡實際在跑的版本後來還有修改（2026-11-27 加了 sleep latch），沒有放進這個 repo。授權 MIT，見 [LICENSE](LICENSE)。
