# Flutter App 开发路线图

> 本文档为从零开始构建 Travel Menu Bot 跨平台客户端（iOS + Android）的完整实施指南。
> 后端 API 已就绪，可直接对接。

---

## 一、当前后端就绪状态（可对接清单）

| 模块 | 端点 | 状态 |
|------|------|------|
| OAuth 登录 | `POST /api/v1/auth/login` | 已就绪 |
| 刷新 Token | `POST /api/v1/auth/refresh` | 已就绪 |
| 用户资料 | `GET/PUT /api/v1/users/me` | 已就绪 |
| 手机号绑定 | `POST /api/v1/users/bind-phone` / `verify-code` | 已就绪 |
| 菜单分析 | `POST /api/v1/menu/analyze` / `status/{task_id}` | 已就绪 |
| 分析历史 | `GET /api/v1/menu/history` | 已就绪 |
| 收藏管理 | `POST/GET/DELETE /api/v1/dishes/favorites` | 已就绪 |
| 点餐记录 | `POST/GET/DELETE /api/v1/orders` | 已就绪 |
| 菜品话术 | `POST /api/v1/dishes/{session_id}/{seq}/order` | 已就绪 |
| 菜品背景 | `GET /api/v1/dishes/{session_id}/{seq}/lore` | 已就绪 |
| FCM Token | `POST /api/v1/users/fcm-token` | 已就绪 |
| Cloudinary 签名 | `GET /api/v1/upload/signature` | 已就绪 |
| 公开菜单 | `GET /api/v1/tenants/{slug}` / `/menu` | 已就绪 |

**环境需求**：
- Flutter SDK >= 3.19.0（推荐稳定版 latest）
- Dart >= 3.3.0
- Xcode（iOS 编译）
- Android Studio + SDK（Android 编译）
- Firebase 项目（用于推送和 OAuth）

---

## 二、技术选型

| 功能 | 推荐包 | 版本 |
|------|--------|------|
| HTTP 请求 | `dio` | ^5.4.0 |
| 状态管理 | `flutter_riverpod` | ^2.5.0 |
| 路由导航 | `go_router` | ^13.0.0 |
| 本地存储 | `shared_preferences` | ^2.2.0 |
| 图片选择 | `image_picker` | ^1.0.7 |
| 图片上传 | `dio` + 后端签名直传 Cloudinary | - |
| 扫码 | `mobile_scanner` | ^4.0.0 |
| Firebase 核心 | `firebase_core` | ^2.27.0 |
| Firebase 认证 | `firebase_auth` | ^4.17.0 |
| Firebase 消息 | `firebase_messaging` | ^14.7.0 |
| Google 登录 | `google_sign_in` | ^6.2.0 |
| Apple 登录 | `sign_in_with_apple` | ^5.0.0 |
| 本地缓存图片 | `cached_network_image` | ^3.3.0 |
| JSON 序列化 | `freezed` + `json_serializable` | ^2.4.0 |

---

## 三、阶段划分与实施步骤

### 阶段 1：项目搭建与基础框架（预估 1-2 天）

**目标**：创建项目、配置环境、搭建基础目录结构和路由。

**步骤**：
1. 创建 Flutter 项目
   ```bash
   flutter create --org com.yourcompany travel_menu_app
   cd travel_menu_app
   ```
2. 添加依赖到 `pubspec.yaml`
3. 配置 Firebase（iOS + Android）
   - 在 Firebase Console 创建项目
   - 下载 `GoogleService-Info.plist`（iOS）和 `google-services.json`（Android）
   - 参考 `docs/firebase-push-notification-setup-guide.md`
4. 配置 Cloudinary（可选，因为通过后端签名上传）
5. 设计目录结构：
   ```
   lib/
   ├── main.dart
   ├── app.dart                 # MaterialApp + Router
   ├── router.dart              # go_router 配置
   ├── providers/               # Riverpod providers
   ├── models/                  # 数据模型（freezed）
   ├── services/                # API 服务层
   ├── screens/                 # 页面
   ├── widgets/                 # 公共组件
   └── utils/                   # 工具函数
   ```
6. 实现 `ApiService` 基础类（Dio 封装 + Token 自动附加 + 401 自动刷新）
7. 实现 `AuthService`（Token 读写、登录状态管理）

**验收标准**：
- App 能在 iOS 模拟器和 Android 模拟器上编译运行
- 显示空白首页，无报错
- Dio 能正常调用后端 `/healthz` 接口

---

### 阶段 2：认证体系（预估 2-3 天）

**目标**：实现完整的登录、注册、Token 管理流程。

**步骤**：
1. 设计登录页 UI（Apple / Google 登录按钮）
2. 集成 Google Sign-In
   - 配置 `google-services.json` / `GoogleService-Info.plist`
   - 获取 idToken 后调用后端 `POST /api/v1/auth/login`
3. 集成 Apple Sign-In
   - 配置 Apple Developer 的 Sign in with Apple
   - 获取 idToken 后调用后端登录
4. Token 管理
   - 登录成功后保存 `access_token` + `refresh_token` 到 `shared_preferences`
   - 每次 HTTP 请求自动附加 `Authorization: Bearer <token>`
   - Token 过期时自动调用 `/api/v1/auth/refresh`
5. 登录状态持久化
   - App 启动时检查本地 Token，有效则自动登录
   - 无效则跳转登录页
6. 登录成功后跳转首页

**验收标准**：
- Google 登录成功，获取后端 JWT
- Apple 登录成功，获取后端 JWT
- Token 过期后自动刷新
- 杀死 App 重新打开后保持登录状态

---

### 阶段 3：核心功能 — 菜单拍照与翻译（预估 3-4 天）

**目标**：实现菜单拍照、上传、AI 分析、结果展示的完整流程。

**步骤**：
1. 首页 UI 设计
   - 大按钮：拍照 / 从相册选择
   - 底部 Tab：首页 / 历史 / 我的
2. 图片选择与压缩
   - `image_picker` 选图
   - 压缩图片（最长边 1024px，质量 85%，控制上传大小）
3. 图片上传流程
   - 先调用后端 `GET /api/v1/upload/signature` 获取 Cloudinary 签名
   - 使用 Dio 直传图片到 Cloudinary
   - 获取 `secure_url`
4. 调用分析接口
   - `POST /api/v1/menu/analyze` 传入图片 URL
   - 获取 `task_id`
   - 轮询 `GET /api/v1/menu/status/{task_id}` 直到完成
5. 结果展示页
   - 列表展示菜品（original_name、translated_name、safety 状态）
   - 过敏原高亮显示
   - 点击菜品进入详情
6. 菜品详情页
   - 显示完整信息（编号、名称、安全状态、属性、过敏原）
   - "生成点餐话术"按钮 → 调用 `POST .../order`
   - "菜品背景"按钮 → 调用 `GET .../lore`
   - "收藏"按钮 → 调用 `POST .../favorite`

**验收标准**：
- 拍照后成功上传 Cloudinary
- 后端返回 AI 分析结果
- 结果页正确展示菜品列表和过敏原
- 话术和背景故事正常获取

---

### 阶段 4：用户数据与个人中心（预估 2-3 天）

**目标**：用户资料管理、收藏、历史记录。

**步骤**：
1. 用户资料页
   - 显示/编辑：目标语言、UI 语言、家乡货币、目的地国家
   - 过敏原设置（多选或输入）
   - 调用 `GET/PUT /api/v1/users/me`
2. 手机号绑定（可选，如果需要）
   - 输入手机号 → `POST /api/v1/users/bind-phone`
   - 输入验证码 → `POST /api/v1/users/verify-code`
3. 收藏列表页
   - `GET /api/v1/dishes/favorites`
   - 展示菜品名称、翻译、备注
   - 左滑删除
4. 历史记录页
   - `GET /api/v1/menu/history`
   - 按时间倒序展示分析历史
   - 点击进入结果页
5. 点餐记录页
   - `GET /api/v1/orders`
   - 展示消费记录

**验收标准**：
- 资料修改后后端同步更新
- 收藏列表正常显示和删除
- 历史记录可查看详情

---

### 阶段 5：扫码查看商家菜单（预估 1-2 天）

**目标**：C 端用户扫描商家二维码查看菜单。

**步骤**：
1. 集成扫码功能
   - `mobile_scanner` 扫码页
   - 解析二维码中的商家 slug（如 `https://yourapp.com/tenants/bali-cafe`）
2. 商家信息页
   - `GET /api/v1/tenants/{slug}`
   - 展示商家名称、Logo、地址
3. 商家菜单页
   - `GET /api/v1/tenants/{slug}/menu`
   - 展示菜品列表（与 AI 分析结果页 UI 复用）

**验收标准**：
- 扫码成功跳转到对应商家菜单
- 未激活商家显示友好提示

---

### 阶段 6：推送通知与优化（预估 1-2 天）

**目标**：接收菜单分析完成推送。

**步骤**：
1. 配置 Firebase Messaging
   - iOS：配置 APNs 证书
   - Android：自动支持 FCM
2. App 启动时获取 FCM Token
   - `FirebaseMessaging.instance.getToken()`
   - 调用 `POST /api/v1/users/fcm-token` 上报后端
3. 处理前台/后台/终止状态的推送
   - 前台：显示 SnackBar 提示
   - 后台/终止：点击通知跳转分析结果页
4. Token 刷新监听
   - `onTokenRefresh` 时重新上报后端

**验收标准**：
- 后端推送消息时 App 能收到
- 点击推送能跳转到正确页面

---

### 阶段 7：商家后台 App 端（可选，低优先级）

**目标**：商家管理员在手机上管理菜单。

**说明**：商家后台功能（创建菜品、编辑菜单）目前通过 Admin Dashboard Web 端实现。如果需要 App 端：
- 复用现有登录体系（`merchant_admin` 角色）
- 新增 "商家后台" Tab
- 对接 `GET/POST/PUT/DELETE /admin/api/v1/merchant/menu`

**建议**：Phase 1 先不做，等 C 端用户量起来后再考虑。

---

## 四、API 对接速查表

```dart
// 基础 URL（根据环境切换）
const String baseUrl = 'https://your-render-url.com';

// 认证头
Options authOptions(String token) => Options(
  headers: {'Authorization': 'Bearer $token'},
);

// 核心接口
POST   /api/v1/auth/login              {provider, id_token}
POST   /api/v1/auth/refresh             {refresh_token}
GET    /api/v1/users/me
PUT    /api/v1/users/me                 {target_language, allergen_list, ...}
POST   /api/v1/menu/analyze             {image_url}
GET    /api/v1/menu/status/{task_id}
GET    /api/v1/menu/history
POST   /api/v1/dishes/{sid}/{seq}/favorite
GET    /api/v1/dishes/favorites
POST   /api/v1/orders                   {dish_name, price_original, ...}
GET    /api/v1/orders
POST   /api/v1/users/fcm-token          {fcm_token, platform}
GET    /api/v1/upload/signature
GET    /api/v1/tenants/{slug}
GET    /api/v1/tenants/{slug}/menu
```

---

## 五、开发顺序建议

作为新手，建议严格按照以下顺序开发，**不要跳阶段**：

```
阶段 1 → 阶段 2 → 阶段 3 → 阶段 4 → 阶段 5 → 阶段 6
(搭建)   (登录)   (拍照)   (个人)   (扫码)   (推送)
```

**每个阶段的交付标准**：
- 该阶段所有功能在 iOS 和 Android 上都能正常运行
- 功能与后端 API 完整对接
- 自测无阻塞性 Bug

---

## 六、常见问题

**Q：iOS 和 Android 需要写两套代码吗？**
> 不需要。Flutter 的核心优势就是一套 Dart 代码跑两个平台。只有 Firebase 配置文件和 Apple/Google 登录的底层配置需要分别设置。

**Q：后端 API 地址怎么管理？**
> 建议用 `flutter_dotenv` 管理环境变量，开发环境连本地 `http://localhost:8000`，生产环境连 Render 地址。

**Q：图片上传到 Cloudinary 还是直接传后端？**
> 通过后端签名直传 Cloudinary，不经过后端服务器，节省带宽。流程：App → 后端获取签名 → 直传 Cloudinary → 拿到 URL → 调用分析接口。

**Q：需要买 Mac 才能开发 iOS 吗？**
> 是的。iOS 编译和真机调试必须使用 Mac + Xcode。如果没有 Mac，可以先开发 Android 版本，功能完全一致，后期借 Mac 打包 iOS 即可。

---

## 七、当前行动项

1. **安装 Flutter 开发环境**
   - 官网：https://docs.flutter.dev/get-started/install
   - 验证：`flutter doctor` 全部打勾

2. **创建项目**
   ```bash
   flutter create travel_menu_app
   ```

3. **配置 Firebase**
   - 参考 `docs/firebase-push-notification-setup-guide.md`
   - 下载配置文件放到对应目录

4. **开始阶段 1 开发**
   - 按照本文档"阶段 1"步骤实施

---

*文档生成时间：2026-05-19*
*对应后端版本：feat/phase1-backend-refactor 分支，850 tests passing*
