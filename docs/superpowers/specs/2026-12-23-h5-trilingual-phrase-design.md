# H5 点餐话术多语对照与前端优化设计

## 目标

- H5「给服务员看这句话」生成真正的当地语言点餐话术，并以「当地语言 / English / 当前界面语言」多语对照展示，附过敏提醒卡。
- 在 H5「我的」增加「旅游目的地」输入，保存到 `destination_country`，用于推断当地语言与本地贴士。
- 压缩底部导航栏（菜单 / 历史 / 我的）的高度。

## 非目标

- 不改 WhatsApp 话术流程（根目录 `phrase_generator.py`）。
- 不改数据库 schema、不新增后端必填字段。
- 不为 Flutter 客户端新增必填契约；`phrase_text` 保持可用。

## 方案

- `services/phrase_generator.py` 从同步模板改为异步 Gemini 生成，输入菜名原文、译名、过敏原、目的地、用户界面语言，输出结构化 JSON：
  - `items[]`: `original_name`, `local_text`, `transliteration`, `english_text`, `user_text`
  - `allergy_card`: 同样的 `local_text` / `transliteration` / `english_text` / `user_text`
  - `local_language_code` / `local_language_name`
- `user_text` 使用用户的 `ui_language`（30 种语言）；界面语言为英文时不重复渲染 `user_text` 行。
- `OrderPhraseResponse` 保留 `phrase_text`（由多语内容拼成，兼容 Flutter），新增可选 `items`、`allergy_card`、`local_language_code`、`local_language_name`、`user_language_code`、`user_language_name`。
- 失败处理：429 / 配置或 API 错误返回友好提示文本，路由仍返回 200 与 `phrase_text`，结构化字段为空。
- H5 话术卡片按语言名称分行展示，当地语言突出，音译小字；语言名取 `TMB_I18N.languages`，未知回退到接口返回的名称。
- H5「我的」新增 `#destination-input`，读取/保存 `destination_country`；切换界面语言保留未保存输入。新增 i18n key：`destination`、`destination_placeholder`、`destination_hint`（30 语言）。
- 拍照分析 `_run_menu_analysis` 也把 `destination_country` 传给 `analyze_visual`。
- 底部 `.tabbar` padding 由 8px 降到 4px，`.tab` `min-height` 由 48px 降到 40px、字号 12.5px→11.5px，并同步减少页面底部留白。

## 约束

- 过敏原信息不得省略或弱化；每个菜品话术与过敏卡都要覆盖用户过敏原。
- 不使用 `target_language` 当当地语言；当地语言由菜名原文、目的地与目的地国家推断。
- 兼容无 `i18n.js` 的静态中文兜底。
