# Cloudinary 图片云存储配置指南

> 本文档为 Travel Menu Bot 项目接入图片持久化存储所需，涵盖 Cloudinary 账号注册、上传预设配置、Flutter 集成及后端签名接口设计。
> 信息更新于 2026-05-18，实际政策以 [Cloudinary 官方文档](https://cloudinary.com/documentation) 为准。

---

## 一、概述

当前 MVP 架构中，用户上传的菜单照片仅在内存中处理（OCR → 分析 → 回发），分析完成后即丢弃。这导致：
- 用户无法回看原图
- 跨设备无法同步历史记录
- 进程重启后（Render 免费层）所有数据丢失

**技术方案**：Cloudinary 托管图片，SQLite 存储 `image_url`。Cloudinary 提供免费层 + 自动图片压缩/格式转换，适合 MVP。

**为什么不选 AWS S3？**
- S3 需额外配置 CDN（CloudFront）才能获得全球加速
- Cloudinary = 存储 + CDN + 图片处理三合一，更适合图片密集型应用
- Cloudinary 免费层对小型项目更友好

---

## 二、费用与限额

| 项目 | Free Tier | 超出后 |
|------|-----------|--------|
| **月费** | $0（无需信用卡） | 按用量计费 |
| **存储空间** | 25 GB | $0.25/GB/月 |
| **月度 Credits** | 25 credits | 约 $0.04-0.10/credit |
| **Transformations** | 包含在 credits 中 | 同上 |
| **CDN Delivery** | 包含在 credits 中 | 同上 |
| **用户/账号数** | 3 用户 / 1 账号 | 升级计划 |

> 💡 **Credit 计算**：1 credit ≈ 1GB 的 transformations/optimizations。对于菜单照片（单张压缩后 100-300KB），25 credits 可处理约 10 万张图片，对 MVP 完全够用。

---

## 三、账号注册与初始配置

### 第一步：注册账号

1. 访问 [cloudinary.com](https://cloudinary.com)
2. 点击 **"Sign Up for Free"**
3. 填写邮箱、密码、Cloud Name（全局唯一，如 `travel-menu`）
4. 验证邮箱

### 第二步：获取 API 凭证

登录后进入 **Dashboard**，记录以下信息：

| 字段 | 示例 | 用途 |
|------|------|------|
| **Cloud Name** | `travel-menu` | 所有 API 调用必需 |
| **API Key** | `123456789012345` | 客户端/后端标识 |
| **API Secret** | `xxxxxxxxxxxxxxxx` | **仅后端使用**，用于签名 |

> ⚠️ **API Secret 绝不能泄露到客户端代码中**。生产环境必须使用 Signed Upload（后端生成签名）。

### 第三步：创建 Upload Preset

Upload Preset 定义了上传行为的默认规则。

1. Dashboard → **Settings** → **Upload** → **Upload presets**
2. 点击 **Add upload preset**
3. 配置：
   - **Preset name**：`flutter_unsigned`（开发测试用）或 `flutter_signed`（生产用）
   - **Signing mode**：
     - 开发：`Unsigned`（客户端直接上传，无需签名）
     - 生产：`Signed`（必须由后端生成签名）
   - **Folder**：`travel_menu_bot/{timestamp}`（自动按日期归档）
   - **Allowed formats**：`jpg,jpeg,png,webp,heic`
   - **Max file size**：`10 MB`
   - **Image transformation**：可勾选 **Eager transformations** 如 `q_auto:good`（自动质量优化）
4. 点击 **Save**

---

## 四、Flutter 客户端集成

### 4.1 依赖

```yaml
dependencies:
  cloudinary_flutter: ^1.3.0
  cloudinary_url_gen: ^1.0.0
  image_picker: ^1.0.0
  http: ^1.5.0
```

### 4.2 初始化

```dart
import 'package:cloudinary_flutter/cloudinary_context.dart';
import 'package:cloudinary_url_gen/cloudinary.dart';

void main() {
  CloudinaryContext.cloudinary = Cloudinary.fromCloudName(
    cloudName: 'YOUR_CLOUD_NAME',
  );
  runApp(const MyApp());
}
```

### 4.3 无签名上传（开发调试）

```dart
import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;

Future<String?> uploadToCloudinary(File file) async {
  const cloudName = 'YOUR_CLOUD_NAME';
  const uploadPreset = 'flutter_unsigned';

  final url = Uri.parse('https://api.cloudinary.com/v1_1/$cloudName/image/upload');
  final request = http.MultipartRequest('POST', url)
    ..fields['upload_preset'] = uploadPreset
    ..files.add(await http.MultipartFile.fromPath('file', file.path));

  final response = await request.send();
  if (response.statusCode == 200) {
    final data = jsonDecode(await response.stream.bytesToString());
    return data['secure_url'];  // 如 https://res.cloudinary.com/.../image.jpg
  }
  return null;
}
```

**返回关键字段**：
- `secure_url`：HTTPS 图片访问地址（存入数据库）
- `public_id`：Cloudinary 内部 ID（用于后续删除/替换）
- `format`：实际保存格式（Cloudinary 可能自动转 WebP）
- `bytes`：文件大小

### 4.4 图片展示（带自动压缩）

```dart
import 'package:cloudinary_flutter/image/cld_image.dart';
import 'package:cloudinary_url_gen/transformation/resize/resize.dart';
import 'package:cloudinary_url_gen/transformation/transformation.dart';

CldImageWidget(
  publicId: 'your_public_id',
  transformation: Transformation()
    ..resize(Resize.scale()..width(800))
    ..delivery(Delivery.quality(Quality.auto()))
    ..delivery(Delivery.format(Format.auto())),
)
```

**URL 拼接方式**（不依赖 SDK）：

```
https://res.cloudinary.com/{cloud_name}/image/upload/
w_800,q_auto,f_auto/{public_id}
```

参数说明：
- `w_800`：宽度 800px
- `q_auto`：自动质量（视觉无损压缩）
- `f_auto`：自动格式（Chrome 发 WebP，Safari 发 JPEG/HEIC）

---

## 五、后端签名接口设计（生产必需）

无签名上传虽然简单，但存在安全风险：任何人拿到你的 upload preset 就可以向你的 Cloudinary 账号上传文件。生产环境必须使用 **Signed Upload**。

### 5.1 签名生成（Python）

```bash
uv pip install cloudinary
```

```python
import cloudinary
from cloudinary.utils import api_sign_request
import time
import os

cloudinary.config(
    cloud_name=os.environ["CLOUDINARY_CLOUD_NAME"],
    api_key=os.environ["CLOUDINARY_API_KEY"],
    api_secret=os.environ["CLOUDINARY_API_SECRET"],
)

def generate_upload_signature() -> dict:
    """为 Flutter 客户端生成一次性上传签名。"""
    timestamp = int(time.time())
    params_to_sign = {
        "timestamp": timestamp,
        "upload_preset": "flutter_signed",
    }
    signature = api_sign_request(params_to_sign, cloudinary.config().api_secret)
    return {
        "signature": signature,
        "timestamp": timestamp,
        "api_key": cloudinary.config().api_key,
        "cloud_name": cloudinary.config().cloud_name,
    }
```

### 5.2 REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/api/v1/upload/signature` | 获取 Cloudinary 上传签名（需 JWT 认证） |

**响应**：

```json
{
  "signature": "abc123...",
  "timestamp": 1716048000,
  "api_key": "123456789012345",
  "cloud_name": "travel-menu"
}
```

### 5.3 Flutter 端使用签名上传

```dart
Future<String?> uploadSigned(File file, Map<String, dynamic> sig) async {
  final url = Uri.parse(
    'https://api.cloudinary.com/v1_1/${sig["cloud_name"]}/image/upload',
  );
  final request = http.MultipartRequest('POST', url)
    ..fields['upload_preset'] = 'flutter_signed'
    ..fields['api_key'] = sig['api_key']
    ..fields['timestamp'] = sig['timestamp'].toString()
    ..fields['signature'] = sig['signature']
    ..files.add(await http.MultipartFile.fromPath('file', file.path));

  final response = await request.send();
  // ... 处理响应
}
```

---

## 六、数据库 Schema 扩展

为支持图片持久化，需扩展 `menu_sessions` 表：

```sql
ALTER TABLE menu_sessions ADD COLUMN image_url TEXT;
ALTER TABLE menu_sessions ADD COLUMN cloudinary_public_id TEXT;
```

**后端上传流程**（Worker 分析完成后）：

1. Worker 将原始图片字节上传到 Cloudinary（使用后端 SDK 或 Admin API）
2. 获得 `secure_url` 和 `public_id`
3. 调用 `update_menu_session_image(session_id, secure_url, public_id)`
4. 前端通过 `image_url` 直接展示

---

## 七、优化与最佳实践

### 7.1 客户端预压缩

上传前先用 `image_picker` 压缩，减少流量和 Credit 消耗：

```dart
final picked = await picker.pickImage(
  source: ImageSource.camera,
  maxWidth: 1920,
  maxHeight: 1920,
  imageQuality: 85,
);
```

### 7.2 懒加载与缩略图

菜单历史列表展示缩略图，详情页展示原图：

```dart
// 列表缩略图：200px 宽
final thumbnailUrl =
    'https://res.cloudinary.com/$cloudName/image/upload/w_200,q_auto/$publicId';

// 详情大图：1200px 宽
final fullUrl =
    'https://res.cloudinary.com/$cloudName/image/upload/w_1200,q_auto/$publicId';
```

### 7.3 清理策略

用户注销（`delete: all`）时，应同时删除 Cloudinary 上的图片：

```python
import cloudinary.uploader

cloudinary.uploader.destroy(public_id)
```

> 注意：Cloudinary 的 `destroy` 需要 API Secret，因此必须由后端调用。

---

## 八、常见问题（FAQ）

**Q1：Cloudinary 免费层够用吗？**
> A：对 MVP 完全够用。假设月活 1000 用户，每人上传 10 张菜单照片，单张 200KB，总存储约 2GB，远低于 25GB 上限。Transformations 约 2GB/月，在 25 credits 内。

**Q2：可以直接用 Render 的磁盘存图片吗？**
> A：Render 免费层的磁盘是 ephemeral（容器重启/冷启动后丢失）。即使付费加 persistent disk，也不如 Cloudinary 自带 CDN 加速和自动压缩。

**Q3：中国大陆访问 Cloudinary 速度快吗？**
> A：Cloudinary 全球 CDN 节点覆盖亚洲。中国大陆无专门节点，但访问速度通常可接受（比直接访问美西服务器快）。如需极致体验，可考虑国内替代方案（如七牛云、又拍云），但配置复杂度更高。

**Q4：用户上传的图片会被公开访问吗？**
> A：默认情况下，上传到 Cloudinary 的图片是**公开可访问**的（任何人拿到 URL 即可查看）。如需隐私保护：
- 使用 **Authenticated URLs**（带签名和过期时间）
- 或设置 **Restricted** 文件夹 + 后端代理访问
- MVP 阶段建议保持默认公开（菜单照片不含敏感信息）

**Q5：如何批量删除旧图片？**
> A：Cloudinary Dashboard → **Media Library** 支持批量选择和删除。也可通过 API：`cloudinary.api.delete_resources([public_id1, public_id2])`。

---

## 九、申请检查清单

- [ ] 注册 Cloudinary 账号并验证邮箱
- [ ] 记录 Cloud Name、API Key、API Secret
- [ ] 创建 Upload Preset（开发用 Unsigned，生产用 Signed）
- [ ] 配置允许格式（jpg/jpeg/png/webp/heic）和最大文件尺寸
- [ ] 将 API Secret 写入后端 `.env`（绝不提交到 Git）
- [ ] 实现 `/api/v1/upload/signature` 签名接口
- [ ] Flutter 端集成 `cloudinary_flutter` + `image_picker`
- [ ] 测试无签名上传成功并拿到 `secure_url`
- [ ] 测试图片压缩参数（w_800,q_auto,f_auto）效果
- [ ] 在用户注销流程中加入 `cloudinary.uploader.destroy`

---

## 十、官方资源

| 资源 | 链接 |
|-----|------|
| Cloudinary 官网 | https://cloudinary.com |
| Flutter Quick Start | https://cloudinary.com/documentation/flutter_quick_start |
| Upload API 参考 | https://cloudinary.com/documentation/image_upload_api_reference |
| Upload Presets 文档 | https://cloudinary.com/documentation/upload_presets |
| Python SDK | https://cloudinary.com/documentation/django_python_integration |
| pub.dev 包 | https://pub.dev/packages/cloudinary_flutter |
