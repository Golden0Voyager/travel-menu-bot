# Firebase Cloud Messaging + APNs 推送通知配置指南

> 本文档为 Travel Menu Bot 项目 Flutter 客户端接入推送通知所需，涵盖 Firebase 项目创建、FCM 集成、Apple APNs 密钥申请及后端 Token 管理接口设计。
> 信息更新于 2026-05-18，实际政策以 [Firebase 官方文档](https://firebase.google.com/docs/cloud-messaging) 和 [Apple Developer](https://developer.apple.com) 为准。

---

## 一、概述

推送通知是移动端 App 的核心能力，用于：
- 菜单分析完成提醒（异步任务结束后通知用户）
- 每日额度重置提醒
- 运营消息（新功能上线、优惠活动）

**技术方案**：Firebase Cloud Messaging (FCM) 统一承载 Android + iOS 推送。iOS 端 FCM 通过 APNs 下发，开发者无需自建推送服务器。

---

## 二、前置条件

### 2.1 账号与费用

| 服务 | 费用 | 必需？ |
|------|------|--------|
| **Firebase 项目** | 免费（FCM 无用量限制） | ✅ 必须 |
| **Apple Developer Program** | **99 美元/年** | ✅ iOS 必须 |
| **Google Play 开发者账号** | 25 美元一次性 | ❌ 仅上架 Google Play 时需要 |

> ⚠️ **关键门槛**：没有 Apple Developer Program 就无法创建 APNs 密钥，iOS 推送完全不可用。

### 2.2 开发环境

- Flutter SDK 3.0+
- 物理 iPhone（iOS Simulator **无法接收推送通知**，这是 Apple 限制）
- Android 真机或带 Google Play Services 的模拟器

---

## 三、Firebase 项目创建与配置

### 第一步：创建 Firebase 项目

1. 访问 [Firebase Console](https://console.firebase.google.com)
2. 点击 **"Create a project"**
3. 输入项目名称（如 `travel-menu-bot`）
4. **关闭** Google Analytics（MVP 阶段不需要）
5. 等待项目创建完成

### 第二步：注册应用

#### Android

1. 进入项目 → **Project Settings** → **Your apps** → 点击 Android 图标 **"+ Add app"**
2. 输入 **Android package name**：与 `android/app/build.gradle` 中的 `applicationId` 一致（如 `com.yourcompany.travelmenu`）
3. 输入 **App nickname**（可选）
4. 下载 `google-services.json`
5. 将 `google-services.json` 放入 `android/app/` 目录

#### iOS

1. 点击 iOS 图标 **"+ Add app"**
2. 输入 **Apple bundle ID**：与 Xcode 中 Runner 的 Bundle Identifier 一致
3. 下载 `GoogleService-Info.plist`
4. 将 `GoogleService-Info.plist` 放入 `ios/Runner/` 目录（通过 Xcode 的 **"Add Files"** 导入，确保勾选 **Target: Runner**）

### 第三步：使用 FlutterFire CLI（推荐方式）

```bash
# 1. 安装 Firebase CLI
npm install -g firebase-tools
firebase login

# 2. 安装 FlutterFire CLI
dart pub global activate flutterfire_cli

# 3. 在 Flutter 项目根目录执行
flutterfire configure
```

**作用**：自动生成 `lib/firebase_options.dart`，并自动放置平台配置文件。

---

## 四、Apple APNs 密钥申请

### 方式 A：APNs Authentication Key (.p8) ⭐ 推荐

| 优势 | 说明 |
|------|------|
| 一份密钥通吃开发/生产环境 | 无需为 sandbox 和 production 分别配置 |
| 永不过期 | 区别于每年需续期的 SSL 证书 |
| 配置简单 | 上传一次即可 |

**申请流程**：

1. 登录 [Apple Developer Portal](https://developer.apple.com)
2. 进入 **Certificates, Identifiers & Profiles** → **Keys**
3. 点击 **(+)** 创建新密钥
4. **Key Name**：如 `Firebase-APNs-Key`
5. **勾选 "Apple Push Notifications service (APNs)"**
6. 点击 **Continue** → **Register**
7. **⚠️ 立即下载 `.p8` 文件**（**只能下载一次**，丢失需重新创建）
8. 记录页面显示的 **Key ID**
9. 记录 [Membership](https://developer.apple.com/account) 页面的 **Team ID**

**上传到 Firebase**：

1. Firebase Console → **Project Settings** → **Cloud Messaging**
2. 找到 **Apple app configuration**
3. 选择 **APNs Authentication Key**
4. 上传 `.p8` 文件
5. 填入 **Key ID** 和 **Team ID**
6. 点击 **Upload**

### 方式 B：APNs SSL 证书（legacy，不推荐）

- 需分别为 Development 和 Production 创建 `.cer` 证书
- 每年需续期，易过期导致推送失效
- 仅当你需要**直接连接 APNs 而不经过 FCM** 时才考虑

---

## 五、Flutter 客户端集成

### 5.1 依赖

```yaml
# pubspec.yaml
dependencies:
  firebase_core: ^3.0.0
  firebase_messaging: ^15.0.0
  flutter_local_notifications: ^17.0.0
```

### 5.2 核心代码

```dart
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'firebase_options.dart';

// ⚠️ 必须标注，否则 release 模式会被 tree shaking 移除
@pragma('vm:entry-point')
Future<void> _firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  // 后台消息处理：如更新本地数据库
}

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  FirebaseMessaging.onBackgroundMessage(_firebaseMessagingBackgroundHandler);
  runApp(const MyApp());
}
```

### 5.3 iOS Xcode 配置

1. 打开 `ios/Runner.xcworkspace`
2. 选中 **Runner** target → **Signing & Capabilities**
3. 点击 **+ Capability**，添加：
   - ✅ **Push Notifications**
   - ✅ **Background Modes** → 勾选 **"Remote notifications"**
4. `ios/Podfile` 中确保：`platform :ios, '12.0'`

### 5.4 Android 配置

```xml
<!-- android/app/src/main/AndroidManifest.xml -->
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />

<application ...>
  <meta-data
    android:name="com.google.firebase.messaging.default_notification_icon"
    android:resource="@drawable/ic_stat_notification" />
</application>
```

```gradle
// android/app/build.gradle
apply plugin: 'com.google.gms.google-services'
```

---

## 六、后端 Token 管理接口设计

Flutter 获取 FCM Token 后需上报后端，后端维护 `user_id → fcm_token` 映射。

### 6.1 数据库表扩展

```sql
ALTER TABLE user_profiles ADD COLUMN fcm_token TEXT;
ALTER TABLE user_profiles ADD COLUMN platform TEXT;  -- 'ios' | 'android'
```

### 6.2 新增 REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| `POST` | `/api/v1/user/fcm-token` | 注册/更新 FCM Token |
| `DELETE` | `/api/v1/user/fcm-token` | 注销 Token（用户退出登录时） |

**Schema**：

```python
class FcmTokenRequest(BaseModel):
    fcm_token: str
    platform: Literal["ios", "android"]
```

### 6.3 服务端推送（Python firebase-admin）

```bash
uv pip install firebase-admin
```

```python
import firebase_admin
from firebase_admin import messaging, credentials

cred = credentials.Certificate("firebase-service-account.json")
firebase_admin.initialize_app(cred)

def send_push(user_fcm_token: str, title: str, body: str, data: dict | None = None):
    message = messaging.Message(
        notification=messaging.Notification(title=title, body=body),
        data=data or {},
        token=user_fcm_token,
        android=messaging.AndroidConfig(
            notification=messaging.AndroidNotification(channel_id="high_importance")
        ),
        apns=messaging.APNSConfig(
            payload=messaging.APNSPayload(aps=messaging.Aps(content_available=True))
        ),
    )
    return messaging.send(message)
```

**`firebase-service-account.json` 获取**：
- Firebase Console → **Project Settings** → **Service accounts** → **Generate new private key**

---

## 七、测试验证

### 7.1 从 Firebase Console 测试

1. Firebase Console → **Engage** → **Messaging** → **Create your first campaign**
2. 选择 **"Firebase Notification messages"**
3. 输入 Title / Body
4. 选择 **"Send to device"** → 粘贴 Flutter 端打印的 FCM Token
5. 点击 **Review** → **Publish**

### 7.2 从后端测试

```python
# 在 Python shell 中测试
token = "DEVICE_FCM_TOKEN_HERE"
response = send_push(token, "测试标题", "这是一条测试推送", {"screen": "home"})
print(f"发送成功: {response}")
```

### 7.3 三种状态验证

| 应用状态 | 预期行为 | 验证方式 |
|---------|---------|---------|
**前台** | Android：弹出自定义通知；iOS：系统不弹，需 `flutter_local_notifications` 补弹 | 观察是否有通知横幅 |
**后台** | 系统通知栏显示，点击打开 App | 按 Home 键后发送 |
**已杀死** | 系统通知栏显示，点击冷启动 App | 完全划掉 App 后发送 |

---

## 八、常见问题（FAQ）

**Q1：iOS 推送在模拟器上测试不了怎么办？**
> A：Apple 限制，APNs 只能下发到真机。必须准备一部 iPhone（iOS 12.0+）。

**Q2：FCM Token 会变化吗？**
> A：会。应用卸载重装、清除数据、或长时间未使用时 Token 可能刷新。Flutter 应监听 `onTokenRefresh` 并实时上报后端。

**Q3：Apple Developer 账号可以用个人账号吗？**
> A：可以。个人/公司账号都支持 APNs，只是 App Store 上架时显示的名称不同。

**Q4：Firebase 项目可以和现有项目共用吗？**
> A：可以。如果已有 Firebase 项目，直接在其中添加 Android/iOS App 即可。

**Q5：推送到达率如何？**
> A：FCM 官方承诺 99%+ 送达率。但用户关闭通知权限、省电模式、或网络极差时可能延迟/丢失。关键业务不应 100% 依赖推送。

**Q6：国内用户（无 Google Play 服务）怎么办？**
> A：中国大陆 Android 手机通常无 Google Play Services，FCM 不可用。如需覆盖大陆用户，需额外接入第三方推送（如极光推送、友盟）。MVP 阶段可暂不支持。

---

## 九、申请检查清单

- [ ] 注册 Firebase 项目并创建 Android / iOS 应用
- [ ] 下载 `google-services.json` 和 `GoogleService-Info.plist`
- [ ] 注册 Apple Developer Program（99 美元/年）
- [ ] 创建 APNs Authentication Key（.p8）并记录 Key ID、Team ID
- [ ] 将 .p8 密钥上传到 Firebase Console
- [ ] Xcode 中添加 Push Notifications + Background Modes 能力
- [ ] 获取 Firebase Admin SDK service account JSON（后端用）
- [ ] 物理 iPhone 上测试通过三种状态（前台/后台/已杀死）

---

## 十、官方资源

| 资源 | 链接 |
|-----|------|
| Firebase Console | https://console.firebase.google.com |
| Firebase Flutter 文档 | https://firebase.flutter.dev |
| FCM 官方文档 | https://firebase.google.com/docs/cloud-messaging |
| Apple Developer Portal | https://developer.apple.com |
| FlutterFire CLI 指南 | https://firebase.google.com/docs/flutter/setup |
| firebase-admin Python SDK | https://firebase.google.com/docs/admin/setup |
