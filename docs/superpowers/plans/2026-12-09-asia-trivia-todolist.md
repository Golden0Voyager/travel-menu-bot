# 亚洲美食冷知识扩充 Todolist

> 目标：每个国家池 ≥30 条；内容只讲食物、文化、习俗、风土，不做过敏/风险提醒。
> 每条格式：中文一句为主，保留「中文常用名 + 英文名（Latin 转写）+ 当地语言原生写法」中的地道表达；单条 JS 长度 ≤60。
> 资料收集：网页搜索（agent-reach web 渠道 / 自带搜索）+ 公开网页正文核对（菜名、本地写法、习俗），不凭印象编造习俗。
> 流程（每国一遍）：调研来源 → 起草 30+ 条 → 去重/长度/措辞检查 → 入池 + 补地区识别写法（中文/英文/城市/当地语言）→ 更新并跑 Node harness 与 pytest → 提交。
> 节奏：不赶 PR，一国一收口；全部完成后统一开 PR（或按用户指示分批）。

## 国家顺序（亚洲主流目的地优先）

- [x] TH 泰国（现有 12 + 新增 18 → 30；来源：Wikipedia List of Thai dishes 泰文原名表 + agent-reach web 检索糯米饭习俗）
- [x] ID 印尼（现有 10 + 新增 20 → 30；来源：agent-reach web 检索 Wikivoyage Indonesian cuisine 等）
- [x] VN 越南（新建 30；来源：agent-reach web 检索 Vietnam Tourism 21 must-try dishes）
- [x] JP 日本（新建 30；来源：agent-reach web 检索核对天妇罗起源、大阪烧做法差异）
- [x] KR 韩国（新建 30；来源：agent-reach web 检索核对 LA 排骨来历与腌泡菜习俗）
- [x] MY 马来西亚（新建 30；来源：agent-reach web 检索核对肉骨茶典故等）
- [x] SG 新加坡（新建 30；来源：agent-reach web 检索 UNESCO 小贩文化名录（2020 入选））
- [x] PH 菲律宾（新建 30；来源：agent-reach web 检索菲律宾菜肴谱系核对）
- [x] CN 中国（新建 30；来源：agent-reach web 检索核对兰州牛肉面清汤做法等）
- [x] TW 台湾（新建 30；来源：agent-reach web 检索核对珍珠奶茶 1986 双城起源争议等）
- [x] HK 香港（新建 30；来源：agent-reach web 检索核对港式奶茶/菠萝包/蛋挞列入非遗清单）
- [x] IN 印度（新建 30；来源：agent-reach web 检索核对 dhaba 公路餐馆传统等）

## 收尾

- [x] WORLD 池复核：全库审计无池内/跨池同文案重复（386 条、≤60 字、无过敏措辞）
- [x] 跑全量测试 + ruff，截图更新（`docs/assets/2026-12-09-asia-trivia.png`）
- [x] 更新 HANDOFF.md / TASKS.md
- [ ] 开 PR（待用户拍板；本地分支未推送）

## 进度记录

- 2026-12-09：建分支 `feat/asia-trivia-expansion`；TH 完成（+18 → 30，含泰文原名与กรุงเทพฯ 等别名），Node harness 全绿。
- 2026-12-09：ID 完成（+20 → 30，含巴厘岛/日惹/爪哇等别名），Node harness 全绿。
- 2026-12-09：VN 完成（新建 30，含河内/西贡河粉差异、会安高楼面等），Node harness 全绿。
- 2026-12-09：JP 完成（新建 30，含拉面流派、跨年荞麦面、大阪烧南北差异等）；「识别不了」示例改用巴西。
- 2026-12-09：KR 完成（新建 30，含腌泡菜仪式、LA 排骨、泡菜冰箱等），Node harness 全绿。
- 2026-12-09：MY 完成（新建 30，含椰浆饭国菜、肉骨茶无茶、槟城酸辣 laksa 等），Node harness 全绿。
- 2026-12-09：SG 完成（新建 30，含小贩中心非遗、加东叻沙、捞鱼生等），Node harness 全绿。
- 2026-12-09：PH 完成（新建 30，含阿斗波、长桌手抓饭、生日长面等），Node harness 全绿。
- 2026-12-09：CN 完成（新建 30，八大菜系地域代表：麻婆豆腐、兰州牛肉面、鸳鸯锅等），Node harness 全绿。
- 2026-12-09：TW 完成（新建 30，含珍珠奶茶双城起源争议、担仔面、棺材板等），Node harness 全绿。
- 2026-12-09：HK 完成（新建 30，含丝袜奶茶、菠萝包、推车点心等），Node harness 全绿。
- 2026-12-09：IN 完成（新建 30，南印早餐、北印咖喱、dhaba 公路餐馆等），Node harness 全绿。12 国全部入池。

## 已定规则（沿用已合并设计）

- 播放不变：每 3 秒一条，先 3 条目的地池（随机不重复），之后世界池洗牌，相邻不重复；识别不了直接世界池。
- `destination_country` 归一化：trim + 小写后整词匹配别名表（英文/代码/中文/主要城市/当地语言写法）。
- 测试门禁：Node harness 断言每池数量、条内唯一、≤60 字、轮播顺序；无 node 时 pytest skip。
