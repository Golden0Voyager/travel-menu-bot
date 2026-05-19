"""多语言模板系统。dict-based，轻量无依赖。

支持 30 种语言，找不到对应语言时 fallback 到 en。
"""

from config import settings

# 所有语言代码：
# en, zh, zh-tw, ja, ko,
# es, de, fr, ru, it, pt, nl, pl, sv, da, no, fi, cs, hu,
# el, tr, uk, ar, he,
# hi, vi, th, id, ms, tl

_TEMPLATES: dict[str, dict[str, str]] = {

    "welcome_new": {
        "en": "👋 *Welcome to AI Travel Menu Assistant*",
        "zh": "👋 *欢迎使用 AI 旅行点餐助手*",
        "zh-tw": "👋 *歡迎使用 AI 旅行點餐助手*",
        "ja": "👋 *AI トラベルメニューアシスタントへようこそ*",
        "ko": "👋 *AI 여행 메뉴 어시스턴트에 오신 것을 환영합니다*",
        "es": "👋 *Bienvenido al Asistente de Menú AI*",
        "de": "👋 *Willkommen beim AI-Reisemenü-Assistenten*",
        "fr": "👋 *Bienvenue sur l'Assistant Menu AI*",
        "ru": "👋 *Добро пожаловать в AI-помощник по меню*",
        "it": "👋 *Benvenuto nell'Assistente Menu AI*",
        "pt": "👋 *Bem-vindo ao Assistente de Menu AI*",
        "nl": "👋 *Welkom bij de AI Reismenu-assistent*",
        "pl": "👋 *Witamy w Asystencie Menu AI*",
        "sv": "👋 *Välkommen till AI-resemenyassistenten*",
        "da": "👋 *Velkommen til AI-rejsemenuassistenten*",
        "no": "👋 *Velkommen til AI-reisemenyassistenten*",
        "fi": "👋 *Tervetuloa AI-ravintolamenun avustajaan*",
        "cs": "👋 *Vítejte v AI asistentovi jídelníčku*",
        "hu": "👋 *Üdvözöljük az AI étlap-asszisztensben*",
        "el": "👋 *Καλώς ήρθατε στον AI Βοηθό Μενού*",
        "tr": "👋 *AI Menü Asistanına Hoş Geldiniz*",
        "uk": "👋 *Ласкаво просимо до AI-помічника меню*",
        "ar": "👋 *مرحباً بك في مساعد قائمة الطعام AI*",
        "he": "👋 *ברוכים הבאים לעוזר התפריט AI*",
        "hi": "👋 *AI ट्रैवल मेनू असिस्टेंट में आपका स्वागत है*",
        "vi": "👋 *Chào mừng đến với Trợ lý Menu AI*",
        "th": "👋 *ยินดีต้อนรับสู่ผู้ช่วยเมนูอาหาร AI*",
        "id": "👋 *Selamat datang di Asisten Menu AI*",
        "ms": "👋 *Selamat datang ke Pembantu Menu AI*",
        "tl": "👋 *Maligayang pagdating sa AI Travel Menu Assistant*",
    },

    "welcome_back": {
        "en": "👋 *Hello*",
        "zh": "👋 *您好*",
        "zh-tw": "👋 *您好*",
        "ja": "👋 *こんにちは*",
        "ko": "👋 *안녕하세요*",
        "es": "👋 *Hola*",
        "de": "👋 *Hallo*",
        "fr": "👋 *Bonjour*",
        "ru": "👋 *Здравствуйте*",
        "it": "👋 *Ciao*",
        "pt": "👋 *Olá*",
        "nl": "👋 *Hallo*",
        "pl": "👋 *Cześć*",
        "sv": "👋 *Hej*",
        "da": "👋 *Hej*",
        "no": "👋 *Hei*",
        "fi": "👋 *Hei*",
        "cs": "👋 *Ahoj*",
        "hu": "👋 *Szia*",
        "el": "👋 *Γεια σας*",
        "tr": "👋 *Merhaba*",
        "uk": "👋 *Привіт*",
        "ar": "👋 *مرحباً*",
        "he": "👋 *שלום*",
        "hi": "👋 *नमस्ते*",
        "vi": "👋 *Xin chào*",
        "th": "👋 *สวัสดี*",
        "id": "👋 *Halo*",
        "ms": "👋 *Hai*",
        "tl": "👋 *Kumusta*",
    },

    "guide": {
        "en": (
            "\n\n"
            "- Send `allergy: peanuts, shrimp` to record allergens\n"
            "- Send a *menu photo* and I'll translate + flag risks\n"
            "- Send `lang: zh` to switch language\n"
            "- Send `currency: JPY` to set your home currency\n\n"
            "_Current allergens: {allergens}_\n"
            "_Daily quota: {limit} times_"
        ),
        "zh": (
            "\n\n"
            "- 发送 `allergy: 花生, 虾` 来记录过敏原\n"
            "- 发送 *菜单照片* 我会翻译 + 筛查风险\n"
            "- 发送 `lang: en` 切换语言\n"
            "- 发送 `currency: CNY` 设置本币\n\n"
            "_当前过敏原配置: {allergens}_\n"
            "_每日额度: {limit} 次_"
        ),
        "zh-tw": (
            "\n\n"
            "- 傳送 `allergy: 花生, 蝦` 來記錄過敏原\n"
            "- 傳送 *菜單照片* 我會翻譯 + 篩查風險\n"
            "- 傳送 `lang: en` 切換語言\n"
            "- 傳送 `currency: TWD` 設定本幣\n\n"
            "_目前過敏原設定: {allergens}_\n"
            "_每日額度: {limit} 次_"
        ),
        "ja": (
            "\n\n"
            "- `allergy: ピーナッツ, エビ` でアレルゲンを記録\n"
            "- *メニュー写真* を送信すると翻訳+リスク判定\n"
            "- `lang: en` で言語を切替\n"
            "- `currency: JPY` で通貨を設定\n\n"
            "_現在のアレルゲン: {allergens}_\n"
            "_1日の利用回数: {limit} 回_"
        ),
        "ko": (
            "\n\n"
            "- `allergy: 땅콩, 새우` 로 알레르기 정보 기록\n"
            "- *메뉴 사진* 을 보내면 번역 + 위험 분석\n"
            "- `lang: en` 으로 언어 전환\n"
            "- `currency: KRW` 로 통화 설정\n\n"
            "_현재 알레르기 설정: {allergens}_\n"
            "_일일 한도: {limit} 회_"
        ),
        "es": (
            "\n\n"
            "- Envía `allergy: cacahuetes, camarones` para registrar alérgenos\n"
            "- Envía una *foto del menú* y lo traduciré + marcaré riesgos\n"
            "- Envía `lang: en` para cambiar idioma\n"
            "- Envía `currency: EUR` para configurar tu moneda\n\n"
            "_Alérgenos actuales: {allergens}_\n"
            "_Cuota diaria: {limit} veces_"
        ),
        "de": (
            "\n\n"
            "- Sende `allergy: Erdnüsse, Garnelen` um Allergene zu speichern\n"
            "- Sende ein *Menüfoto* und ich übersetze + markiere Risiken\n"
            "- Sende `lang: en` um die Sprache zu wechseln\n"
            "- Sende `currency: EUR` um deine Währung einzustellen\n\n"
            "_Aktuelle Allergene: {allergens}_\n"
            "_Tägliches Limit: {limit} Mal_"
        ),
        "fr": (
            "\n\n"
            "- Envoyez `allergy: arachides, crevettes` pour enregistrer vos allergènes\n"
            "- Envoyez une *photo du menu* et je traduirai + signalerai les risques\n"
            "- Envoyez `lang: en` pour changer de langue\n"
            "- Envoyez `currency: EUR` pour définir votre devise\n\n"
            "_Allergènes actuels : {allergens}_\n"
            "_Quota quotidien : {limit} fois_"
        ),
        "ru": (
            "\n\n"
            "- Отправьте `allergy: арахис, креветки` для записи аллергенов\n"
            "- Отправьте *фото меню* — я переведу и отмечу риски\n"
            "- Отправьте `lang: en` для смены языка\n"
            "- Отправьте `currency: RUB` для установки валюты\n\n"
            "_Текущие аллергены: {allergens}_\n"
            "_Дневной лимит: {limit} раз_"
        ),
        "it": (
            "\n\n"
            "- Invia `allergy: arachidi, gamberi` per registrare gli allergeni\n"
            "- Invia una *foto del menu* e tradurrò + segnalerò i rischi\n"
            "- Invia `lang: en` per cambiare lingua\n"
            "- Invia `currency: EUR` per impostare la valuta\n\n"
            "_Allergeni attuali: {allergens}_\n"
            "_Quota giornaliera: {limit} volte_"
        ),
        "pt": (
            "\n\n"
            "- Envie `allergy: amendoim, camarão` para registrar alérgenos\n"
            "- Envie uma *foto do menu* e eu traduzo + sinalizo riscos\n"
            "- Envie `lang: en` para mudar o idioma\n"
            "- Envie `currency: BRL` para definir sua moeda\n\n"
            "_Alérgenos atuais: {allergens}_\n"
            "_Cota diária: {limit} vezes_"
        ),
        "nl": (
            "\n\n"
            "- Stuur `allergy: pinda's, garnalen` om allergenen vast te leggen\n"
            "- Stuur een *menufoto* en ik vertaal + markeer risico's\n"
            "- Stuur `lang: en` om van taal te wisselen\n"
            "- Stuur `currency: EUR` om je valuta in te stellen\n\n"
            "_Huidige allergenen: {allergens}_\n"
            "_Dagelijks quotum: {limit} keer_"
        ),
        "pl": (
            "\n\n"
            "- Wyślij `allergy: orzeszki, krewetki` aby zapisać alergeny\n"
            "- Wyślij *zdjęcie menu* — przetłumaczę + oznaczę ryzyko\n"
            "- Wyślij `lang: en` aby zmienić język\n"
            "- Wyślij `currency: PLN` aby ustawić walutę\n\n"
            "_Obecne alergeny: {allergens}_\n"
            "_Dzienny limit: {limit} razy_"
        ),
        "sv": (
            "\n\n"
            "- Skicka `allergy: jordnötter, räkor` för att registrera allergener\n"
            "- Skicka ett *menyfoto* så översätter jag + markerar risker\n"
            "- Skicka `lang: en` för att byta språk\n"
            "- Skicka `currency: SEK` för att ställa in valuta\n\n"
            "_Nuvarande allergener: {allergens}_\n"
            "_Daglig kvot: {limit} gånger_"
        ),
        "da": (
            "\n\n"
            "- Send `allergy: jordnødder, rejer` for at registrere allergener\n"
            "- Send et *menufoto* og jeg oversætter + markerer risici\n"
            "- Send `lang: en` for at skifte sprog\n"
            "- Send `currency: DKK` for at indstille valuta\n\n"
            "_Nuværende allergener: {allergens}_\n"
            "_Daglig kvote: {limit} gange_"
        ),
        "no": (
            "\n\n"
            "- Send `allergy: peanøtter, reker` for å registrere allergener\n"
            "- Send et *menybilde* og jeg oversetter + markerer risiko\n"
            "- Send `lang: en` for å bytte språk\n"
            "- Send `currency: NOK` for å sette valuta\n\n"
            "_Nåværende allergener: {allergens}_\n"
            "_Daglig kvote: {limit} ganger_"
        ),
        "fi": (
            "\n\n"
            "- Lähetä `allergy: pähkinät, katkaravut` tallentaaksesi allergeenit\n"
            "- Lähetä *menuvalokuva* niin käännän + merkitsen riskit\n"
            "- Lähetä `lang: en` vaihtaaksesi kieltä\n"
            "- Lähetä `currency: EUR` asettaaksesi valuutan\n\n"
            "_Nykyiset allergeenit: {allergens}_\n"
            "_Päivittäinen kiintiö: {limit} kertaa_"
        ),
        "cs": (
            "\n\n"
            "- Pošlete `allergy: arašídy, krevety` pro záznam alergenů\n"
            "- Pošlete *foto menu* a já přeložím + označím rizika\n"
            "- Pošlete `lang: en` pro změnu jazyka\n"
            "- Pošlete `currency: CZK` pro nastavení měny\n\n"
            "_Současné alergeny: {allergens}_\n"
            "_Denní limit: {limit} krát_"
        ),
        "hu": (
            "\n\n"
            "- Küldd el: `allergy: mogyoró, garnéla` az allergének rögzítéséhez\n"
            "- Küldj egy *étlapfotót* és lefordítom + jelölöm a kockázatokat\n"
            "- Küldd el: `lang: en` a nyelv váltásához\n"
            "- Küldd el: `currency: HUF` a pénznem beállításához\n\n"
            "_Jelenlegi allergének: {allergens}_\n"
            "_Napi kvóta: {limit} alkalom_"
        ),
        "el": (
            "\n\n"
            "- Στείλε `allergy: φιστίκια, γαρίδες` για καταγραφή αλλεργιογόνων\n"
            "- Στείλε *φωτογραφία μενού* και θα μεταφράσω + επισημάνω κινδύνους\n"
            "- Στείλε `lang: en` για αλλαγή γλώσσας\n"
            "- Στείλε `currency: EUR` για ρύθμιση νομίσματος\n\n"
            "_Τρέχοντα αλλεργιογόνα: {allergens}_\n"
            "_Ημερήσιο όριο: {limit} φορές_"
        ),
        "tr": (
            "\n\n"
            "- `allergy: fıstık, karides` göndererek alerjenleri kaydedin\n"
            "- *Menü fotoğrafı* gönderin, çevirip riskleri işaretleyeceğim\n"
            "- `lang: en` göndererek dil değiştirin\n"
            "- `currency: TRY` göndererek para birimi ayarlayın\n\n"
            "_Mevcut alerjenler: {allergens}_\n"
            "_Günlük kota: {limit} kez_"
        ),
        "uk": (
            "\n\n"
            "- Надішліть `allergy: арахіс, креветки` для запису алергенів\n"
            "- Надішліть *фото меню* — я перекладу та позначу ризики\n"
            "- Надішліть `lang: en` для зміни мови\n"
            "- Надішліть `currency: UAH` для встановлення валюти\n\n"
            "_Поточні алергени: {allergens}_\n"
            "_Денний ліміт: {limit} разів_"
        ),
        "ar": (
            "\n\n"
            "- أرسل `allergy: فول سوداني, جمبري` لتسجيل مسببات الحساسية\n"
            "- أرسل *صورة القائمة* وسأترجم + أحدد المخاطر\n"
            "- أرسل `lang: en` لتغيير اللغة\n"
            "- أرسل `currency: SAR` لتعيين العملة\n\n"
            "_مسببات الحساسية الحالية: {allergens}_\n"
            "_الحصة اليومية: {limit} مرات_"
        ),
        "he": (
            "\n\n"
            "- שלח `allergy: בוטנים, שרימפס` כדי לתעד אלרגנים\n"
            "- שלח *תמונת תפריט* ואתרגם + אסמן סיכונים\n"
            "- שלח `lang: en` כדי להחליף שפה\n"
            "- שלח `currency: ILS` כדי להגדיר מטבע\n\n"
            "_אלרגנים נוכחיים: {allergens}_\n"
            "_מכסה יומית: {limit} פעמים_"
        ),
        "hi": (
            "\n\n"
            "- एलर्जी दर्ज करने के लिए `allergy: मूंगफली, झींगा` भेजें\n"
            "- *मेनू फ़ोटो* भेजें और मैं अनुवाद + जोखिम चिह्नित करूंगा\n"
            "- भाषा बदलने के लिए `lang: en` भेजें\n"
            "- मुद्रा सेट करने के लिए `currency: INR` भेजें\n\n"
            "_वर्तमान एलर्जी: {allergens}_\n"
            "_दैनिक कोटा: {limit} बार_"
        ),
        "vi": (
            "\n\n"
            "- Gửi `allergy: đậu phộng, tôm` để ghi nhận dị ứng\n"
            "- Gửi *ảnh thực đơn* và tôi sẽ dịch + cảnh báo rủi ro\n"
            "- Gửi `lang: en` để đổi ngôn ngữ\n"
            "- Gửi `currency: VND` để đặt tiền tệ\n\n"
            "_Dị ứng hiện tại: {allergens}_\n"
            "_Hạn mức hàng ngày: {limit} lần_"
        ),
        "th": (
            "\n\n"
            "- ส่ง `allergy: ถั่ว, กุ้ง` เพื่อบันทึกสารก่อภูมิแพ้\n"
            "- ส่ง *รูปเมนู* แล้วฉันจะแปล + แจ้งเตือนความเสี่ยง\n"
            "- ส่ง `lang: en` เพื่อเปลี่ยนภาษา\n"
            "- ส่ง `currency: THB` เพื่อตั้งค่าสกุลเงิน\n\n"
            "_สารก่อภูมิแพ้ปัจจุบัน: {allergens}_\n"
            "_โควตารายวัน: {limit} ครั้ง_"
        ),
        "id": (
            "\n\n"
            "- Kirim `allergy: kacang, udang` untuk mencatat alergen\n"
            "- Kirim *foto menu* dan saya akan menerjemahkan + menandai risiko\n"
            "- Kirim `lang: en` untuk mengubah bahasa\n"
            "- Kirim `currency: IDR` untuk mengatur mata uang\n\n"
            "_Alergen saat ini: {allergens}_\n"
            "_Kuota harian: {limit} kali_"
        ),
        "ms": (
            "\n\n"
            "- Hantar `allergy: kacang, udang` untuk merekod alergen\n"
            "- Hantar *foto menu* dan saya akan menterjemah + menanda risiko\n"
            "- Hantar `lang: en` untuk menukar bahasa\n"
            "- Hantar `currency: MYR` untuk menetapkan mata wang\n\n"
            "_Alergen semasa: {allergens}_\n"
            "_Kuota harian: {limit} kali_"
        ),
        "tl": (
            "\n\n"
            "- Magpadala ng `allergy: mani, hipon` para itala ang mga allergen\n"
            "- Magpadala ng *menu photo* at isasalin ko + markahan ang mga panganib\n"
            "- Magpadala ng `lang: en` para magpalit ng wika\n"
            "- Magpadala ng `currency: PHP` para itakda ang pera\n\n"
            "_Kasalukuyang allergen: {allergens}_\n"
            "_Araw-araw na quota: {limit} beses_"
        ),
    },

    "allergy_set_ok": {
        "en": "✅ *Settings saved!*\nAllergens recorded: *{allergens}*\n_You can now send menu photos_",
        "zh": "✅ *设置成功!*\n已记住您的过敏原: *{allergens}*\n_现在可以发送菜单照片了_",
        "zh-tw": "✅ *設定成功!*\n已記住您的過敏原: *{allergens}*\n_現在可以傳送菜單照片了_",
        "ja": "✅ *設定完了!*\n記録されたアレルゲン: *{allergens}*\n_メニュー写真を送信できます_",
        "ko": "✅ *설정 완료!*\n기록된 알레르기: *{allergens}*\n_이제 메뉴 사진을 보내세요_",
        "es": "✅ *¡Configuración guardada!*\nAlérgenos registrados: *{allergens}*\n_Ahora puedes enviar fotos del menú_",
        "de": "✅ *Einstellungen gespeichert!*\nAllergene: *{allergens}*\n_Du kannst jetzt Menüfotos senden_",
        "fr": "✅ *Paramètres enregistrés !*\nAllergènes : *{allergens}*\n_Vous pouvez maintenant envoyer des photos de menu_",
        "ru": "✅ *Настройки сохранены!*\nАллергены: *{allergens}*\n_Теперь можете отправлять фото меню_",
        "it": "✅ *Impostazioni salvate!*\nAllergeni: *{allergens}*\n_Ora puoi inviare foto del menu_",
        "pt": "✅ *Configurações salvas!*\nAlérgenos: *{allergens}*\n_Agora você pode enviar fotos do menu_",
        "nl": "✅ *Instellingen opgeslagen!*\nAllergenen: *{allergens}*\n_Je kunt nu menufoto's sturen_",
        "pl": "✅ *Ustawienia zapisane!*\nAlergeny: *{allergens}*\n_Teraz możesz wysłać zdjęcia menu_",
        "sv": "✅ *Inställningar sparade!*\nAllergener: *{allergens}*\n_Nu kan du skicka menyfoton_",
        "da": "✅ *Indstillinger gemt!*\nAllergener: *{allergens}*\n_Nu kan du sende menufotos_",
        "no": "✅ *Innstillinger lagret!*\nAllergener: *{allergens}*\n_Nå kan du sende menybilder_",
        "fi": "✅ *Asetukset tallennettu!*\nAllergeenit: *{allergens}*\n_Voit nyt lähettää menuvalokuvia_",
        "cs": "✅ *Nastavení uloženo!*\nAlergeny: *{allergens}*\n_Nyní můžete poslat foto menu_",
        "hu": "✅ *Beállítások mentve!*\nAllergének: *{allergens}*\n_Most már küldhetsz étlapfotókat_",
        "el": "✅ *Ρυθμίσεις αποθηκεύτηκαν!*\nΑλλεργιογόνα: *{allergens}*\n_Τώρα μπορείτε να στείλετε φωτογραφίες μενού_",
        "tr": "✅ *Ayarlar kaydedildi!*\nAlerjenler: *{allergens}*\n_Artık menü fotoğrafı gönderebilirsiniz_",
        "uk": "✅ *Налаштування збережено!*\nАлергени: *{allergens}*\n_Тепер можете надсилати фото меню_",
        "ar": "✅ *تم حفظ الإعدادات!*\nمسببات الحساسية: *{allergens}*\n_يمكنك الآن إرسال صور القائمة_",
        "he": "✅ *ההגדרות נשמרו!*\nאלרגנים: *{allergens}*\n_עכשיו אפשר לשלוח תמונות תפריט_",
        "hi": "✅ *सेटिंग सहेजी गई!*\nएलर्जी: *{allergens}*\n_अब आप मेनू फ़ोटो भेज सकते हैं_",
        "vi": "✅ *Đã lưu cài đặt!*\nDị ứng: *{allergens}*\n_Bây giờ bạn có thể gửi ảnh thực đơn_",
        "th": "✅ *บันทึกการตั้งค่าแล้ว!*\nสารก่อภูมิแพ้: *{allergens}*\n_ตอนนี้คุณสามารถส่งรูปเมนูได้_",
        "id": "✅ *Pengaturan tersimpan!*\nAlergen: *{allergens}*\n_Sekarang Anda bisa mengirim foto menu_",
        "ms": "✅ *Tetapan disimpan!*\nAlergen: *{allergens}*\n_Kini anda boleh menghantar foto menu_",
        "tl": "✅ *Na-save ang settings!*\nAllergens: *{allergens}*\n_Pwede ka nang magpadala ng menu photos_",
    },

    "allergy_too_long": {
        "en": "⚠️ Allergen list too long (>{max_len} chars). Please shorten it.",
        "zh": "⚠️ 过敏原列表过长（>{max_len} 字符），请精简后重试。",
        "zh-tw": "⚠️ 過敏原列表過長（>{max_len} 字元），請精簡後重試。",
        "ja": "⚠️ アレルゲンリストが長すぎます（>{max_len}文字）。短くしてください。",
        "ko": "⚠️ 알레르기 목록이 너무 깁니다 (>{max_len}자). 줄여주세요.",
        "es": "⚠️ Lista demasiado larga (>{max_len} caracteres). Acórtala.",
        "de": "⚠️ Allergenliste zu lang (>{max_len} Zeichen). Bitte kürzen.",
        "fr": "⚠️ Liste trop longue (>{max_len} caractères). Veuillez la raccourcir.",
        "ru": "⚠️ Список слишком длинный (>{max_len} символов). Сократите его.",
        "it": "⚠️ Lista troppo lunga (>{max_len} caratteri). Accorciala.",
        "pt": "⚠️ Lista muito longa (>{max_len} caracteres). Encurte-a.",
        "nl": "⚠️ Lijst te lang (>{max_len} tekens). Kort het in.",
        "pl": "⚠️ Lista za długa (>{max_len} znaków). Skróć ją.",
        "sv": "⚠️ Listan för lång (>{max_len} tecken). Förkorta den.",
        "da": "⚠️ Listen er for lang (>{max_len} tegn). Forkort den.",
        "no": "⚠️ Listen er for lang (>{max_len} tegn). Forkort den.",
        "fi": "⚠️ Lista liian pitkä (>{max_len} merkkiä). Lyhennä sitä.",
        "cs": "⚠️ Seznam příliš dlouhý (>{max_len} znaků). Zkraťte jej.",
        "hu": "⚠️ A lista túl hosszú (>{max_len} karakter). Rövidítsd le.",
        "el": "⚠️ Η λίστα είναι πολύ μεγάλη (>{max_len} χαρακτήρες). Συντομεύστε την.",
        "tr": "⚠️ Liste çok uzun (>{max_len} karakter). Lütfen kısaltın.",
        "uk": "⚠️ Список занадто довгий (>{max_len} символів). Скоротіть його.",
        "ar": "⚠️ القائمة طويلة جداً (>{max_len} حرف). يرجى اختصارها.",
        "he": "⚠️ הרשימה ארוכה מדי (>{max_len} תווים). אנא קצר אותה.",
        "hi": "⚠️ सूची बहुत लंबी है (>{max_len} अक्षर)। कृपया छोटी करें।",
        "vi": "⚠️ Danh sách quá dài (>{max_len} ký tự). Vui lòng rút ngắn.",
        "th": "⚠️ รายการยาวเกินไป (>{max_len} ตัวอักษร) กรุณาย่อให้สั้นลง",
        "id": "⚠️ Daftar terlalu panjang (>{max_len} karakter). Mohon persingkat.",
        "ms": "⚠️ Senarai terlalu panjang (>{max_len} aksara). Sila pendekkan.",
        "tl": "⚠️ Masyadong mahaba ang listahan (>{max_len} characters). Paikliin.",
    },

    "allergy_empty": {
        "en": "⚠️ No valid allergens detected. Example:\n`allergy: peanuts, shrimp`",
        "zh": "⚠️ 未识别到有效过敏原。示例：\n`allergy: peanuts, shrimp`",
        "zh-tw": "⚠️ 未識別到有效過敏原。範例：\n`allergy: peanuts, shrimp`",
        "ja": "⚠️ 有効なアレルゲンが検出されません。例：\n`allergy: peanuts, shrimp`",
        "ko": "⚠️ 유효한 알레르기 정보가 없습니다. 예시:\n`allergy: peanuts, shrimp`",
        "es": "⚠️ No se detectaron alérgenos válidos. Ejemplo:\n`allergy: cacahuetes, camarones`",
        "de": "⚠️ Keine gültigen Allergene erkannt. Beispiel:\n`allergy: Erdnüsse, Garnelen`",
        "fr": "⚠️ Aucun allergène valide détecté. Exemple :\n`allergy: arachides, crevettes`",
        "ru": "⚠️ Аллергены не обнаружены. Пример:\n`allergy: арахис, креветки`",
        "it": "⚠️ Nessun allergene valido. Esempio:\n`allergy: arachidi, gamberi`",
        "pt": "⚠️ Nenhum alérgeno válido. Exemplo:\n`allergy: amendoim, camarão`",
        "nl": "⚠️ Geen geldige allergenen. Voorbeeld:\n`allergy: pinda's, garnalen`",
        "pl": "⚠️ Nie wykryto alergenów. Przykład:\n`allergy: orzeszki, krewetki`",
        "sv": "⚠️ Inga giltiga allergener. Exempel:\n`allergy: jordnötter, räkor`",
        "da": "⚠️ Ingen gyldige allergener. Eksempel:\n`allergy: jordnødder, rejer`",
        "no": "⚠️ Ingen gyldige allergener. Eksempel:\n`allergy: peanøtter, reker`",
        "fi": "⚠️ Ei kelvollisia allergeeneja. Esimerkki:\n`allergy: pähkinät, katkaravut`",
        "cs": "⚠️ Žádné platné alergeny. Příklad:\n`allergy: arašídy, krevety`",
        "hu": "⚠️ Nem találtam allergént. Példa:\n`allergy: mogyoró, garnéla`",
        "el": "⚠️ Δεν βρέθηκαν αλλεργιογόνα. Παράδειγμα:\n`allergy: φιστίκια, γαρίδες`",
        "tr": "⚠️ Geçerli alerjen bulunamadı. Örnek:\n`allergy: fıstık, karides`",
        "uk": "⚠️ Алергени не виявлено. Приклад:\n`allergy: арахіс, креветки`",
        "ar": "⚠️ لم يتم اكتشاف مسببات حساسية. مثال:\n`allergy: فول سوداني, جمبري`",
        "he": "⚠️ לא זוהו אלרגנים. דוגמה:\n`allergy: בוטנים, שרימפס`",
        "hi": "⚠️ कोई एलर्जी नहीं मिली। उदाहरण:\n`allergy: मूंगफली, झींगा`",
        "vi": "⚠️ Không phát hiện dị ứng. Ví dụ:\n`allergy: đậu phộng, tôm`",
        "th": "⚠️ ไม่พบสารก่อภูมิแพ้ ตัวอย่าง:\n`allergy: ถั่ว, กุ้ง`",
        "id": "⚠️ Tidak ada alergen valid. Contoh:\n`allergy: kacang, udang`",
        "ms": "⚠️ Tiada alergen sah. Contoh:\n`allergy: kacang, udang`",
        "tl": "⚠️ Walang valid na allergen. Halimbawa:\n`allergy: mani, hipon`",
    },

    "limit_reached": {
        "en": "⚠️ *Daily quota used up*\n{limit} analyses per day. Try again tomorrow!",
        "zh": "⚠️ *今日额度已用完*\n每人每日限 {limit} 次解析，明天再试吧～",
        "zh-tw": "⚠️ *今日額度已用完*\n每人每日限 {limit} 次解析，明天再試吧～",
        "ja": "⚠️ *本日の利用回数上限*\n1日{limit}回まで。明日またどうぞ！",
        "ko": "⚠️ *오늘의 한도 초과*\n하루 {limit}회까지. 내일 다시 시도하세요!",
        "es": "⚠️ *Cuota diaria agotada*\n{limit} análisis por día. ¡Inténtalo mañana!",
        "de": "⚠️ *Tägliches Limit erreicht*\n{limit} Analysen pro Tag. Morgen wieder!",
        "fr": "⚠️ *Quota quotidien épuisé*\n{limit} analyses par jour. Réessayez demain !",
        "ru": "⚠️ *Дневной лимит исчерпан*\n{limit} анализов в день. Попробуйте завтра!",
        "it": "⚠️ *Quota giornaliera esaurita*\n{limit} analisi al giorno. Riprova domani!",
        "pt": "⚠️ *Cota diária esgotada*\n{limit} análises por dia. Tente amanhã!",
        "nl": "⚠️ *Dagelijks quotum bereikt*\n{limit} analyses per dag. Probeer morgen!",
        "pl": "⚠️ *Dzienny limit wyczerpany*\n{limit} analiz dziennie. Spróbuj jutro!",
        "sv": "⚠️ *Daglig kvot uppnådd*\n{limit} analyser per dag. Försök imorgon!",
        "da": "⚠️ *Daglig kvote brugt*\n{limit} analyser om dagen. Prøv igen i morgen!",
        "no": "⚠️ *Daglig kvote brukt*\n{limit} analyser per dag. Prøv igjen i morgen!",
        "fi": "⚠️ *Päivittäinen kiintiö täynnä*\n{limit} analyysiä päivässä. Yritä huomenna!",
        "cs": "⚠️ *Denní limit vyčerpán*\n{limit} analýz denně. Zkuste zítra!",
        "hu": "⚠️ *Napi kvóta elfogyott*\n{limit} elemzés naponta. Próbáld holnap!",
        "el": "⚠️ *Ημερήσιο όριο*\n{limit} αναλύσεις ημερησίως. Δοκιμάστε αύριο!",
        "tr": "⚠️ *Günlük kota doldu*\nGünde {limit} analiz. Yarın tekrar deneyin!",
        "uk": "⚠️ *Денний ліміт вичерпано*\n{limit} аналізів на день. Спробуйте завтра!",
        "ar": "⚠️ *انتهت الحصة اليومية*\n{limit} تحليلات يومياً. حاول غداً!",
        "he": "⚠️ *המכסה היומית נוצלה*\n{limit} ניתוחים ביום. נסה מחר!",
        "hi": "⚠️ *दैनिक कोटा समाप्त*\nप्रतिदिन {limit} विश्लेषण। कल पुनः प्रयास करें!",
        "vi": "⚠️ *Hết hạn mức hôm nay*\n{limit} lần phân tích/ngày. Thử lại ngày mai!",
        "th": "⚠️ *โควตารายวันหมดแล้ว*\n{limit} ครั้งต่อวัน ลองใหม่พรุ่งนี้!",
        "id": "⚠️ *Kuota harian habis*\n{limit} analisis per hari. Coba lagi besok!",
        "ms": "⚠️ *Kuota harian habis*\n{limit} analisis sehari. Cuba lagi esok!",
        "tl": "⚠️ *Naubos na ang daily quota*\n{limit} analyses bawat araw. Subukan bukas!",
    },

    "analyzing": {
        "en": "🍽️ *AI nutritionist is analyzing the menu*\n_About 10-15 seconds, {remaining} left today_",
        "zh": "🍽️ *AI 营养师正在解析菜单并筛查过敏原*\n_约需 10-15 秒，今日剩余 {remaining} 次_",
        "zh-tw": "🍽️ *AI 營養師正在解析菜單並篩查過敏原*\n_約需 10-15 秒，今日剩餘 {remaining} 次_",
        "ja": "🍽️ *AIがメニューを分析中*\n_約10-15秒、本日残り{remaining}回_",
        "ko": "🍽️ *AI가 메뉴를 분석 중입니다*\n_약 10-15초, 오늘 {remaining}회 남음_",
        "es": "🍽️ *El nutricionista AI está analizando el menú*\n_Unos 10-15 segundos, {remaining} restantes hoy_",
        "de": "🍽️ *AI analysiert das Menü*\n_Ca. 10-15 Sek., heute noch {remaining} übrig_",
        "fr": "🍽️ *L'AI analyse le menu*\n_Environ 10-15 secondes, {remaining} restants aujourd'hui_",
        "ru": "🍽️ *AI анализирует меню*\n_Около 10-15 секунд, осталось {remaining} на сегодня_",
        "it": "🍽️ *L'AI sta analizzando il menu*\n_Circa 10-15 secondi, {remaining} rimanenti oggi_",
        "pt": "🍽️ *AI está analisando o menu*\n_Cerca de 10-15 segundos, {remaining} restantes hoje_",
        "nl": "🍽️ *AI analyseert het menu*\n_Ongeveer 10-15 seconden, {remaining} over vandaag_",
        "pl": "🍽️ *AI analizuje menu*\n_Około 10-15 sekund, pozostało {remaining} dziś_",
        "sv": "🍽️ *AI analyserar menyn*\n_Ca 10-15 sekunder, {remaining} kvar idag_",
        "da": "🍽️ *AI analyserer menuen*\n_Ca. 10-15 sekunder, {remaining} tilbage i dag_",
        "no": "🍽️ *AI analyserer menyen*\n_Ca. 10-15 sekunder, {remaining} igjen i dag_",
        "fi": "🍽️ *AI analysoi menua*\n_Noin 10-15 sekuntia, {remaining} jäljellä tänään_",
        "cs": "🍽️ *AI analyzuje menu*\n_Asi 10-15 sekund, zbývá {remaining} dnes_",
        "hu": "🍽️ *AI elemzi az étlapot*\n_Kb. 10-15 másodperc, ma még {remaining} maradt_",
        "el": "🍽️ *Το AI αναλύει το μενού*\n_Περίπου 10-15 δευτερόλεπτα, {remaining} απομένουν σήμερα_",
        "tr": "🍽️ *AI menüyü analiz ediyor*\n_Yaklaşık 10-15 saniye, bugün {remaining} kaldı_",
        "uk": "🍽️ *AI аналізує меню*\n_Близько 10-15 секунд, залишилось {remaining} на сьогодні_",
        "ar": "🍽️ *AI يحلل القائمة*\n_حوالي 10-15 ثانية، متبقي {remaining} اليوم_",
        "he": "🍽️ *AI מנתח את התפריט*\n_כ-10-15 שניות, נותרו {remaining} היום_",
        "hi": "🍽️ *AI मेनू का विश्लेषण कर रहा है*\n_लगभग 10-15 सेकंड, आज {remaining} शेष_",
        "vi": "🍽️ *AI đang phân tích thực đơn*\n_Khoảng 10-15 giây, còn {remaining} lần hôm nay_",
        "th": "🍽️ *AI กำลังวิเคราะห์เมนู*\n_ประมาณ 10-15 วินาที เหลือ {remaining} ครั้งวันนี้_",
        "id": "🍽️ *AI sedang menganalisis menu*\n_Sekitar 10-15 detik, sisa {remaining} hari ini_",
        "ms": "🍽️ *AI sedang menganalisis menu*\n_Kira-kira 10-15 saat, baki {remaining} hari ini_",
        "tl": "🍽️ *AI ang nag-a-analyze ng menu*\n_Mga 10-15 segundo, {remaining} na lang ngayon_",
    },

    "lang_set_ok": {
        "en": "✅ Language set to *English*.",
        "zh": "✅ 语言已切换为 *中文*。",
        "zh-tw": "✅ 語言已切換為 *繁體中文*。",
        "ja": "✅ 言語を *日本語* に設定しました。",
        "ko": "✅ 언어가 *한국어* 로 설정되었습니다.",
        "es": "✅ Idioma configurado a *Español*.",
        "de": "✅ Sprache auf *Deutsch* eingestellt.",
        "fr": "✅ Langue définie sur *Français*.",
        "ru": "✅ Язык установлен на *Русский*.",
        "it": "✅ Lingua impostata su *Italiano*.",
        "pt": "✅ Idioma definido para *Português*.",
        "nl": "✅ Taal ingesteld op *Nederlands*.",
        "pl": "✅ Język ustawiony na *Polski*.",
        "sv": "✅ Språk inställt på *Svenska*.",
        "da": "✅ Sprog indstillet til *Dansk*.",
        "no": "✅ Språk satt til *Norsk*.",
        "fi": "✅ Kieli asetettu: *Suomi*.",
        "cs": "✅ Jazyk nastaven na *Čeština*.",
        "hu": "✅ Nyelv beállítva: *Magyar*.",
        "el": "✅ Γλώσσα: *Ελληνικά*.",
        "tr": "✅ Dil *Türkçe* olarak ayarlandı.",
        "uk": "✅ Мова встановлена: *Українська*.",
        "ar": "✅ تم تعيين اللغة إلى *العربية*.",
        "he": "✅ השפה הוגדרה ל*עברית*.",
        "hi": "✅ भाषा *हिन्दी* पर सेट की गई।",
        "vi": "✅ Ngôn ngữ đã đặt thành *Tiếng Việt*.",
        "th": "✅ ตั้งค่าภาษาเป็น *ภาษาไทย*",
        "id": "✅ Bahasa diatur ke *Bahasa Indonesia*.",
        "ms": "✅ Bahasa ditetapkan ke *Bahasa Melayu*.",
        "tl": "✅ Wika na-set sa *Filipino*.",
    },

    "lang_invalid": {
        "en": "⚠️ Unsupported language `{value}`. Supported: {supported}",
        "zh": "⚠️ 不支持的语言 `{value}`。支持：{supported}",
        "zh-tw": "⚠️ 不支援的語言 `{value}`。支援：{supported}",
        "ja": "⚠️ サポートされていない言語 `{value}`。対応: {supported}",
        "ko": "⚠️ 지원되지 않는 언어 `{value}`. 지원: {supported}",
        "es": "⚠️ Idioma no compatible `{value}`. Compatibles: {supported}",
        "de": "⚠️ Nicht unterstützte Sprache `{value}`. Unterstützt: {supported}",
        "fr": "⚠️ Langue non supportée `{value}`. Supportées : {supported}",
        "ru": "⚠️ Неподдерживаемый язык `{value}`. Поддерживаемые: {supported}",
        "it": "⚠️ Lingua non supportata `{value}`. Supportate: {supported}",
        "pt": "⚠️ Idioma não suportado `{value}`. Suportados: {supported}",
        "nl": "⚠️ Niet-ondersteunde taal `{value}`. Ondersteund: {supported}",
        "pl": "⚠️ Nieobsługiwany język `{value}`. Obsługiwane: {supported}",
        "sv": "⚠️ Språk stöds ej `{value}`. Stöds: {supported}",
        "da": "⚠️ Ikke-understøttet sprog `{value}`. Understøttede: {supported}",
        "no": "⚠️ Ikke-støttet språk `{value}`. Støttede: {supported}",
        "fi": "⚠️ Ei-tuettu kieli `{value}`. Tuetut: {supported}",
        "cs": "⚠️ Nepodporovaný jazyk `{value}`. Podporované: {supported}",
        "hu": "⚠️ Nem támogatott nyelv `{value}`. Támogatott: {supported}",
        "el": "⚠️ Μη υποστηριζόμενη γλώσσα `{value}`. Υποστηριζόμενες: {supported}",
        "tr": "⚠️ Desteklenmeyen dil `{value}`. Desteklenenler: {supported}",
        "uk": "⚠️ Непідтримувана мова `{value}`. Підтримувані: {supported}",
        "ar": "⚠️ لغة غير مدعومة `{value}`. المدعومة: {supported}",
        "he": "⚠️ שפה לא נתמכת `{value}`. נתמכות: {supported}",
        "hi": "⚠️ असमर्थित भाषा `{value}`। समर्थित: {supported}",
        "vi": "⚠️ Ngôn ngữ không hỗ trợ `{value}`. Hỗ trợ: {supported}",
        "th": "⚠️ ไม่รองรับภาษา `{value}` รองรับ: {supported}",
        "id": "⚠️ Bahasa tidak didukung `{value}`. Didukung: {supported}",
        "ms": "⚠️ Bahasa tidak disokong `{value}`. Disokong: {supported}",
        "tl": "⚠️ Hindi sinusuportahang wika `{value}`. Sinusuportahan: {supported}",
    },

    "currency_set_ok": {
        "en": "✅ Home currency set to *{currency}*. Menu prices will show conversion.",
        "zh": "✅ 本币已设置为 *{currency}*。菜单价格将自动换算。",
        "zh-tw": "✅ 本幣已設定為 *{currency}*。菜單價格將自動換算。",
        "ja": "✅ 通貨を *{currency}* に設定しました。メニュー価格に換算が表示されます。",
        "ko": "✅ 통화가 *{currency}* 로 설정되었습니다. 메뉴 가격에 환산이 표시됩니다.",
        "es": "✅ Moneda configurada a *{currency}*. Los precios mostrarán la conversión.",
        "de": "✅ Währung auf *{currency}* eingestellt. Menüpreise zeigen Umrechnung.",
        "fr": "✅ Devise définie sur *{currency}*. Les prix afficheront la conversion.",
        "ru": "✅ Валюта: *{currency}*. Цены будут с конвертацией.",
        "it": "✅ Valuta impostata su *{currency}*. I prezzi mostreranno la conversione.",
        "pt": "✅ Moeda definida para *{currency}*. Os preços mostrarão a conversão.",
        "nl": "✅ Valuta ingesteld op *{currency}*. Menuprijzen tonen conversie.",
        "pl": "✅ Waluta ustawiona na *{currency}*. Ceny menu pokażą przelicznik.",
        "sv": "✅ Valuta inställd på *{currency}*. Menypriser visar omvandling.",
        "da": "✅ Valuta indstillet til *{currency}*. Menupriser viser omregning.",
        "no": "✅ Valuta satt til *{currency}*. Menypriser viser omregning.",
        "fi": "✅ Valuutta: *{currency}*. Menuhinnat näyttävät muunnoksen.",
        "cs": "✅ Měna nastavena na *{currency}*. Ceny v menu ukáží přepočet.",
        "hu": "✅ Pénznem: *{currency}*. Az étlap árai átváltva jelennek meg.",
        "el": "✅ Νόμισμα: *{currency}*. Οι τιμές θα εμφανίζουν μετατροπή.",
        "tr": "✅ Para birimi *{currency}* olarak ayarlandı. Menü fiyatları dönüşümü gösterecek.",
        "uk": "✅ Валюта: *{currency}*. Ціни будуть з конвертацією.",
        "ar": "✅ تم تعيين العملة إلى *{currency}*. ستظهر الأسعار محولة.",
        "he": "✅ מטבע הוגדר ל-*{currency}*. מחירי התפריט יציגו המרה.",
        "hi": "✅ मुद्रा *{currency}* पर सेट। मेनू मूल्य रूपांतरण दिखाएंगे।",
        "vi": "✅ Tiền tệ đã đặt thành *{currency}*. Giá menu sẽ hiển thị quy đổi.",
        "th": "✅ ตั้งค่าสกุลเงินเป็น *{currency}* ราคาในเมนูจะแสดงการแปลงสกุลเงิน",
        "id": "✅ Mata uang diatur ke *{currency}*. Harga menu akan menampilkan konversi.",
        "ms": "✅ Mata wang ditetapkan ke *{currency}*. Harga menu akan menunjukkan penukaran.",
        "tl": "✅ Currency na-set sa *{currency}*. Ipapakita ang conversion ng presyo.",
    },

    "currency_invalid": {
        "en": "⚠️ Invalid currency code `{value}`. Use 3-letter ISO code (e.g. USD, JPY, EUR).",
        "zh": "⚠️ 无效的货币代码 `{value}`。请使用 3 位 ISO 代码（如 USD, JPY, EUR）。",
        "zh-tw": "⚠️ 無效的貨幣代碼 `{value}`。請使用 3 位 ISO 代碼（如 USD, JPY, EUR）。",
        "ja": "⚠️ 無効な通貨コード `{value}`。3文字のISOコード（例: USD, JPY, EUR）。",
        "ko": "⚠️ 유효하지 않은 통화 코드 `{value}`. 3자리 ISO 코드 사용 (예: USD, JPY, EUR).",
        "es": "⚠️ Código inválido `{value}`. Usa ISO de 3 letras (ej. USD, EUR, MXN).",
        "de": "⚠️ Ungültiger Code `{value}`. 3-Buchstaben-ISO verwenden (z.B. USD, EUR, CHF).",
        "fr": "⚠️ Code invalide `{value}`. Utilisez un code ISO 3 lettres (ex. USD, EUR).",
        "ru": "⚠️ Неверный код `{value}`. Используйте ISO 3 буквы (напр. USD, EUR, RUB).",
        "it": "⚠️ Codice non valido `{value}`. Usa ISO 3 lettere (es. USD, EUR).",
        "pt": "⚠️ Código inválido `{value}`. Use ISO 3 letras (ex. USD, EUR, BRL).",
        "nl": "⚠️ Ongeldige code `{value}`. Gebruik 3-letter ISO (bijv. USD, EUR).",
        "pl": "⚠️ Nieprawidłowy kod `{value}`. Użyj 3-literowego ISO (np. USD, EUR, PLN).",
        "sv": "⚠️ Ogiltig kod `{value}`. Använd 3-bokstavs ISO (t.ex. USD, EUR, SEK).",
        "da": "⚠️ Ugyldig kode `{value}`. Brug 3-bogstavs ISO (f.eks. USD, EUR, DKK).",
        "no": "⚠️ Ugyldig kode `{value}`. Bruk 3-bokstavs ISO (f.eks. USD, EUR, NOK).",
        "fi": "⚠️ Virheellinen koodi `{value}`. Käytä 3-kirjaimista ISO-koodia (esim. USD, EUR).",
        "cs": "⚠️ Neplatný kód `{value}`. Použijte 3písmenný ISO (např. USD, EUR, CZK).",
        "hu": "⚠️ Érvénytelen kód `{value}`. Használj 3 betűs ISO-t (pl. USD, EUR, HUF).",
        "el": "⚠️ Μη έγκυρος κωδικός `{value}`. Χρησιμοποιήστε 3-ψήφιο ISO (π.χ. USD, EUR).",
        "tr": "⚠️ Geçersiz kod `{value}`. 3 harfli ISO kodu kullanın (ör. USD, EUR, TRY).",
        "uk": "⚠️ Невірний код `{value}`. Використовуйте 3-літерний ISO (напр. USD, EUR, UAH).",
        "ar": "⚠️ رمز عملة غير صالح `{value}`. استخدم رمز ISO المكون من 3 أحرف (مثل USD, EUR, SAR).",
        "he": "⚠️ קוד מטבע לא תקין `{value}`. השתמש בקוד ISO בן 3 אותיות (למשל USD, EUR, ILS).",
        "hi": "⚠️ अमान्य मुद्रा कोड `{value}`। 3 अक्षर ISO कोड उपयोग करें (जैसे USD, EUR, INR)।",
        "vi": "⚠️ Mã tiền tệ không hợp lệ `{value}`. Dùng mã ISO 3 chữ cái (VD: USD, EUR, VND).",
        "th": "⚠️ รหัสสกุลเงินไม่ถูกต้อง `{value}` ใช้รหัส ISO 3 ตัวอักษร (เช่น USD, EUR, THB)",
        "id": "⚠️ Kode mata uang tidak valid `{value}`. Gunakan kode ISO 3 huruf (misal USD, EUR, IDR).",
        "ms": "⚠️ Kod mata wang tidak sah `{value}`. Gunakan kod ISO 3 huruf (cth. USD, EUR, MYR).",
        "tl": "⚠️ Invalid na currency code `{value}`. Gumamit ng 3-letter ISO code (hal. USD, EUR, PHP).",
    },

    # --- Phase 3: 会话状态 + 点餐话术 + 数据管理 ---

    "data_deleted": {
        "en": "🗑️ *All your data has been deleted.*\nYour allergens, language/currency settings, and history have been cleared.",
        "zh": "🗑️ *您的所有数据已删除。*\n过敏原、语言/货币设置、历史记录均已清除。",
        "zh-tw": "🗑️ *您的所有資料已刪除。*\n過敏原、語言/貨幣設定、歷史紀錄均已清除。",
        "ja": "🗑️ *すべてのデータを削除しました。*\nアレルゲン、言語/通貨設定、履歴を消去しました。",
        "ko": "🗑️ *모든 데이터가 삭제되었습니다.*\n알레르기, 언어/통화 설정, 기록이 삭제되었습니다.",
        "es": "🗑️ *Todos tus datos han sido eliminados.*",
        "de": "🗑️ *Alle deine Daten wurden gelöscht.*",
        "fr": "🗑️ *Toutes vos données ont été supprimées.*",
        "ru": "🗑️ *Все ваши данные удалены.*",
        "id": "🗑️ *Semua data Anda telah dihapus.*",
        "ms": "🗑️ *Semua data anda telah dipadam.*",
        "th": "🗑️ *ข้อมูลทั้งหมดของคุณถูกลบแล้ว*",
        "vi": "🗑️ *Tất cả dữ liệu của bạn đã được xóa.*",
        "it": "🗑️ *Tutti i tuoi dati sono stati eliminati.*",
        "pt": "🗑️ *Todos os seus dados foram excluídos.*",
        "nl": "🗑️ *Al je gegevens zijn verwijderd.*",
        "pl": "🗑️ *Wszystkie Twoje dane zostały usunięte.*",
        "sv": "🗑️ *All din data har raderats.*",
        "da": "🗑️ *Alle dine data er slettet.*",
        "no": "🗑️ *Alle dataene dine er slettet.*",
        "fi": "🗑️ *Kaikki tietosi on poistettu.*",
        "cs": "🗑️ *Všechna vaše data byla smazána.*",
        "hu": "🗑️ *Az összes adatod törölve lett.*",
        "el": "🗑️ *Όλα τα δεδομένα σας διαγράφηκαν.*",
        "tr": "🗑️ *Tüm verileriniz silindi.*",
        "uk": "🗑️ *Усі ваші дані видалено.*",
        "ar": "🗑️ *تم حذف جميع بياناتك.*",
        "he": "🗑️ *כל הנתונים שלך נמחקו.*",
        "hi": "🗑️ *आपका सारा डेटा हटा दिया गया है।*",
        "tl": "🗑️ *Lahat ng iyong data ay nabura na.*",
    },

    "delete_invalid": {
        "en": "⚠️ To delete all your data, send `delete: all`.",
        "zh": "⚠️ 要删除所有数据，请发送 `delete: all`。",
        "zh-tw": "⚠️ 要刪除所有資料，請傳送 `delete: all`。",
        "ja": "⚠️ すべてのデータを削除するには `delete: all` と送信してください。",
        "ko": "⚠️ 모든 데이터를 삭제하려면 `delete: all` 을 보내세요.",
        "es": "⚠️ Para eliminar todos tus datos, envía `delete: all`.",
        "de": "⚠️ Um alle Daten zu löschen, sende `delete: all`.",
        "fr": "⚠️ Pour supprimer toutes vos données, envoyez `delete: all`.",
        "id": "⚠️ Untuk menghapus semua data, kirim `delete: all`.",
        "ms": "⚠️ Untuk memadam semua data, hantar `delete: all`.",
        "ru": "⚠️ Чтобы удалить все данные, отправьте `delete: all`.",
        "it": "⚠️ Per eliminare tutti i dati, invia `delete: all`.",
        "pt": "⚠️ Para excluir todos os dados, envie `delete: all`.",
        "nl": "⚠️ Stuur `delete: all` om al je gegevens te verwijderen.",
        "pl": "⚠️ Aby usunąć wszystkie dane, wyślij `delete: all`.",
        "sv": "⚠️ Skicka `delete: all` för att radera all data.",
        "da": "⚠️ Send `delete: all` for at slette alle data.",
        "no": "⚠️ Send `delete: all` for å slette alle data.",
        "fi": "⚠️ Poista kaikki tiedot lähettämällä `delete: all`.",
        "cs": "⚠️ Pro smazání všech dat pošlete `delete: all`.",
        "hu": "⚠️ Az összes adat törléséhez küldje el: `delete: all`.",
        "el": "⚠️ Για να διαγράψετε όλα τα δεδομένα, στείλτε `delete: all`.",
        "tr": "⚠️ Tüm verileri silmek için `delete: all` gönderin.",
        "uk": "⚠️ Щоб видалити всі дані, надішліть `delete: all`.",
        "ar": "⚠️ لحذف جميع بياناتك، أرسل `delete: all`.",
        "he": "⚠️ למחיקת כל הנתונים שלך, שלח `delete: all`.",
        "hi": "⚠️ सारा डेटा हटाने के लिए `delete: all` भेजें।",
        "th": "⚠️ หากต้องการลบข้อมูลทั้งหมด ส่ง `delete: all`",
        "vi": "⚠️ Để xóa tất cả dữ liệu, gửi `delete: all`.",
        "tl": "⚠️ Para burahin lahat ng data, ipadala ang `delete: all`.",
    },

    "no_recent_menu": {
        "en": "⚠️ No recent menu found (expires after 30 min). Send a menu photo first, then reply `order 1,3` to get ordering phrases.",
        "zh": "⚠️ 未找到最近的菜单（30 分钟后过期）。请先发送菜单照片，然后回复 `order 1,3` 获取点餐话术。",
        "zh-tw": "⚠️ 未找到最近的菜單（30 分鐘後過期）。請先傳送菜單照片，然後回覆 `order 1,3` 獲取點餐話術。",
        "ja": "⚠️ 最近のメニューが見つかりません（30分で期限切れ）。先にメニュー写真を送信し、`order 1,3` と返信してください。",
        "ko": "⚠️ 최근 메뉴를 찾을 수 없습니다 (30분 후 만료). 메뉴 사진을 먼저 보내고 `order 1,3` 으로 답장하세요.",
        "es": "⚠️ No hay menú reciente (expira tras 30 min). Envía una foto de menú primero, luego responde `order 1,3`.",
        "de": "⚠️ Kein aktuelles Menü (30 Min. gültig). Sende erst ein Menüfoto, dann `order 1,3`.",
        "fr": "⚠️ Aucun menu récent (expire après 30 min). Envoyez d'abord une photo de menu, puis `order 1,3`.",
        "id": "⚠️ Tidak ada menu terbaru (kedaluwarsa setelah 30 menit). Kirim foto menu dulu, lalu balas `order 1,3`.",
        "ms": "⚠️ Tiada menu terkini (tamat tempoh selepas 30 minit). Hantar foto menu dulu, kemudian balas `order 1,3`.",
        "th": "⚠️ ไม่พบเมนูล่าสุด (หมดอายุใน 30 นาที) ส่งรูปเมนูก่อน แล้วตอบ `order 1,3`",
        "vi": "⚠️ Không có menu gần đây (hết hạn sau 30 phút). Hãy gửi ảnh menu trước, rồi trả lời `order 1,3`.",
        "ru": "⚠️ Нет недавнего меню (истекает через 30 мин). Сначала отправьте фото меню, затем ответьте `order 1,3`.",
        "it": "⚠️ Nessun menu recente (scade dopo 30 min). Invia prima una foto del menu, poi rispondi `order 1,3`.",
        "pt": "⚠️ Sem menu recente (expira em 30 min). Envie uma foto do menu primeiro, depois responda `order 1,3`.",
        "nl": "⚠️ Geen recent menu (vervalt na 30 min). Stuur eerst een menufoto, antwoord dan `order 1,3`.",
        "pl": "⚠️ Brak ostatniego menu (wygasa po 30 min). Wyślij najpierw zdjęcie menu, potem odpowiedz `order 1,3`.",
        "sv": "⚠️ Ingen nylig meny (löper ut efter 30 min). Skicka en menybild först, svara sedan `order 1,3`.",
        "da": "⚠️ Ingen nylig menu (udløber efter 30 min). Send et menubillede først, så svar `order 1,3`.",
        "no": "⚠️ Ingen nylig meny (utløper etter 30 min). Send et menybilde først, svar deretter `order 1,3`.",
        "fi": "⚠️ Ei tuoretta menua (vanhenee 30 min). Lähetä menun kuva ensin, vastaa sitten `order 1,3`.",
        "cs": "⚠️ Žádné nedávné menu (vyprší za 30 min). Pošlete foto menu, pak odpovězte `order 1,3`.",
        "hu": "⚠️ Nincs friss menü (30 perc múlva lejár). Először küldjön menüfotót, majd válaszoljon `order 1,3`.",
        "el": "⚠️ Δεν βρέθηκε πρόσφατο μενού (λήγει σε 30 λεπτά). Στείλτε πρώτα φωτογραφία μενού, μετά `order 1,3`.",
        "tr": "⚠️ Yakın zamanlı menü yok (30 dakika sonra dolar). Önce menü fotoğrafı gönderin, sonra `order 1,3` yanıtlayın.",
        "uk": "⚠️ Немає недавнього меню (закінчується через 30 хв). Спочатку надішліть фото меню, потім відповідьте `order 1,3`.",
        "ar": "⚠️ لا توجد قائمة حديثة (تنتهي خلال 30 دقيقة). أرسل صورة قائمة أولاً، ثم رد بـ `order 1,3`.",
        "he": "⚠️ אין תפריט אחרון (פג תוקף לאחר 30 דקות). שלח תחילה תמונת תפריט, ואז השב `order 1,3`.",
        "hi": "⚠️ कोई हाल का मेनू नहीं (30 मिनट बाद समाप्त)। पहले मेनू फोटो भेजें, फिर `order 1,3` का जवाब दें।",
        "tl": "⚠️ Walang kamakailang menu (matatapos sa 30 min). Magpadala muna ng menu photo, tapos sumagot `order 1,3`.",
    },

    "order_invalid": {
        "en": "⚠️ Invalid selection. Menu has {max_index} dishes. Example: `order 1,3`",
        "zh": "⚠️ 无效的选择。当前菜单共 {max_index} 道菜。示例：`order 1,3`",
        "zh-tw": "⚠️ 無效的選擇。目前菜單共 {max_index} 道菜。範例：`order 1,3`",
        "ja": "⚠️ 無効な選択。メニューは {max_index} 品あります。例: `order 1,3`",
        "ko": "⚠️ 잘못된 선택. 메뉴에 {max_index}개 요리. 예: `order 1,3`",
        "es": "⚠️ Selección inválida. El menú tiene {max_index} platos. Ejemplo: `order 1,3`",
        "de": "⚠️ Ungültige Auswahl. Menü hat {max_index} Gerichte. Beispiel: `order 1,3`",
        "fr": "⚠️ Sélection invalide. Le menu a {max_index} plats. Exemple : `order 1,3`",
        "id": "⚠️ Pilihan tidak valid. Menu memiliki {max_index} hidangan. Contoh: `order 1,3`",
        "ms": "⚠️ Pilihan tidak sah. Menu ada {max_index} hidangan. Contoh: `order 1,3`",
        "th": "⚠️ การเลือกไม่ถูกต้อง เมนูมี {max_index} รายการ ตัวอย่าง: `order 1,3`",
        "vi": "⚠️ Lựa chọn không hợp lệ. Menu có {max_index} món. Ví dụ: `order 1,3`",
        "ru": "⚠️ Неверный выбор. В меню {max_index} блюд. Пример: `order 1,3`",
        "it": "⚠️ Selezione non valida. Il menu ha {max_index} piatti. Esempio: `order 1,3`",
        "pt": "⚠️ Seleção inválida. O menu tem {max_index} pratos. Exemplo: `order 1,3`",
        "nl": "⚠️ Ongeldige selectie. Menu heeft {max_index} gerechten. Voorbeeld: `order 1,3`",
        "pl": "⚠️ Nieprawidłowy wybór. Menu ma {max_index} dań. Przykład: `order 1,3`",
        "sv": "⚠️ Ogiltigt val. Menyn har {max_index} rätter. Exempel: `order 1,3`",
        "da": "⚠️ Ugyldigt valg. Menuen har {max_index} retter. Eksempel: `order 1,3`",
        "no": "⚠️ Ugyldig valg. Menyen har {max_index} retter. Eksempel: `order 1,3`",
        "fi": "⚠️ Virheellinen valinta. Menussa on {max_index} ruokaa. Esimerkki: `order 1,3`",
        "cs": "⚠️ Neplatný výběr. Menu má {max_index} jídel. Příklad: `order 1,3`",
        "hu": "⚠️ Érvénytelen választás. A menüben {max_index} étel van. Példa: `order 1,3`",
        "el": "⚠️ Μη έγκυρη επιλογή. Το μενού έχει {max_index} πιάτα. Παράδειγμα: `order 1,3`",
        "tr": "⚠️ Geçersiz seçim. Menüde {max_index} yemek var. Örnek: `order 1,3`",
        "uk": "⚠️ Невірний вибір. У меню {max_index} страв. Приклад: `order 1,3`",
        "ar": "⚠️ اختيار غير صالح. القائمة بها {max_index} طبق. مثال: `order 1,3`",
        "he": "⚠️ בחירה לא חוקית. בתפריט {max_index} מנות. דוגמה: `order 1,3`",
        "hi": "⚠️ अमान्य चयन। मेनू में {max_index} व्यंजन हैं। उदाहरण: `order 1,3`",
        "tl": "⚠️ Maling pagpili. May {max_index} ulam ang menu. Halimbawa: `order 1,3`",
    },

    # --- WhatsApp favorites + orders ---

    "save_ok": {
        "en": "⭐ *Saved to favorites:* {dish}",
        "zh": "⭐ *已收藏：*{dish}",
    },

    "save_invalid": {
        "en": "⚠️ Invalid selection. Menu has {max_index} dishes. Example: `save 1`",
        "zh": "⚠️ 无效的选择。当前菜单共 {max_index} 道菜。示例：`save 1`",
    },

    "favorites_empty": {
        "en": "📭 *No favorites yet.*\nReply `save 1` after analyzing a menu to bookmark a dish.",
        "zh": "📭 *暂无收藏。*\n分析菜单后回复 `save 1` 即可收藏菜品。",
    },

    "favorites_header": {
        "en": "⭐ *Your favorites ({count} dishes):*",
        "zh": "⭐ *我的收藏（{count} 道菜）：*",
    },

    "ate_ok": {
        "en": "📝 *Recorded:* {dish}",
        "zh": "📝 *已记录：*{dish}",
    },

    "records_empty": {
        "en": "📭 *No consumption records yet.*\nReply `ate <dish name>` to log a meal.",
        "zh": "📭 *暂无消费记录。*\n回复 `吃了 菜名` 或 `ate 菜名` 即可记一笔。",
    },

    "records_header": {
        "en": "📝 *Consumption records ({count}):*",
        "zh": "📝 *消费记录（{count} 条）：*",
    },

    "profile_missing": {
        "en": "⚠️ Please send a message or photo first to initialize your profile.",
        "zh": "⚠️ 请先发送一条消息或照片以初始化档案。",
    },

    "generating_phrase": {
        "en": "🗣️ *Generating ordering phrases for {count} dish(es)...*\n_About 5-10 seconds_",
        "zh": "🗣️ *正在生成 {count} 道菜的点餐话术...*\n_约需 5-10 秒_",
        "zh-tw": "🗣️ *正在生成 {count} 道菜的點餐話術...*\n_約需 5-10 秒_",
        "ja": "🗣️ *{count}品の注文フレーズを生成中...*\n_約5-10秒_",
        "ko": "🗣️ *{count}개 요리의 주문 문장 생성 중...*\n_약 5-10초_",
        "es": "🗣️ *Generando frases para pedir {count} plato(s)...*",
        "de": "🗣️ *Bestellsätze für {count} Gericht(e) werden erstellt...*",
        "fr": "🗣️ *Génération des phrases pour commander {count} plat(s)...*",
        "id": "🗣️ *Membuat kalimat pemesanan untuk {count} hidangan...*",
        "ms": "🗣️ *Menjana ayat pesanan untuk {count} hidangan...*",
        "th": "🗣️ *กำลังสร้างประโยคสั่งอาหารสำหรับ {count} รายการ...*",
        "vi": "🗣️ *Đang tạo câu gọi món cho {count} món...*",
        "ru": "🗣️ *Создание фраз для заказа {count} блюд...*",
        "it": "🗣️ *Generazione frasi per ordinare {count} piatto/i...*",
        "pt": "🗣️ *Gerando frases para pedir {count} prato(s)...*",
        "nl": "🗣️ *Bestelzinnen genereren voor {count} gerecht(en)...*",
        "pl": "🗣️ *Tworzenie zdań do zamówienia {count} dań...*",
        "sv": "🗣️ *Skapar beställningsfraser för {count} rätter...*",
        "da": "🗣️ *Genererer bestillingsfraser for {count} retter...*",
        "no": "🗣️ *Genererer bestillingsfraser for {count} retter...*",
        "fi": "🗣️ *Luodaan tilausfraaseja {count} ruoalle...*",
        "cs": "🗣️ *Generuji fráze pro objednání {count} jídel...*",
        "hu": "🗣️ *{count} étel rendelési mondatainak generálása...*",
        "el": "🗣️ *Δημιουργία φράσεων παραγγελίας για {count} πιάτα...*",
        "tr": "🗣️ *{count} yemek için sipariş cümleleri oluşturuluyor...*",
        "uk": "🗣️ *Генерую фрази для замовлення {count} страв...*",
        "ar": "🗣️ *جاري إنشاء عبارات الطلب لـ {count} طبق...*",
        "he": "🗣️ *יוצר משפטי הזמנה ל-{count} מנות...*",
        "hi": "🗣️ *{count} व्यंजन के लिए ऑर्डर वाक्य बनाए जा रहे हैं...*",
        "tl": "🗣️ *Lumilikha ng pang-order na mga parirala para sa {count} ulam...*",
    },

    "disclaimer": {
        "en": "\n\n_⚠️ This analysis is AI-generated and for reference only. Always confirm ingredients directly with the restaurant, especially for serious allergies._",
        "zh": "\n\n_⚠️ 本分析由 AI 生成，仅供参考。严重过敏者请务必与餐厅直接确认食材。_",
        "zh-tw": "\n\n_⚠️ 本分析由 AI 生成，僅供參考。嚴重過敏者請務必與餐廳直接確認食材。_",
        "ja": "\n\n_⚠️ この分析はAI生成で参考用です。重度のアレルギーの場合は必ずレストランに直接確認してください。_",
        "ko": "\n\n_⚠️ 본 분석은 AI 생성이며 참고용입니다. 심각한 알레르기는 반드시 식당에 직접 확인하세요._",
        "es": "\n\n_⚠️ Análisis generado por IA, solo referencia. Confirma ingredientes con el restaurante, especialmente en alergias graves._",
        "de": "\n\n_⚠️ KI-generiert, nur Referenz. Bei ernsten Allergien Zutaten direkt im Restaurant bestätigen._",
        "fr": "\n\n_⚠️ Analyse générée par IA, à titre indicatif. Confirmez toujours avec le restaurant, surtout en cas d'allergie grave._",
        "ru": "\n\n_⚠️ Анализ сгенерирован ИИ, только для справки. При серьёзной аллергии уточните в ресторане._",
        "id": "\n\n_⚠️ Analisis ini dibuat AI, hanya untuk referensi. Selalu konfirmasi bahan langsung dengan restoran, terutama untuk alergi serius._",
        "ms": "\n\n_⚠️ Analisis ini dijana AI, untuk rujukan sahaja. Sentiasa sahkan bahan dengan restoran, terutama untuk alahan serius._",
        "th": "\n\n_⚠️ การวิเคราะห์นี้สร้างโดย AI เพื่ออ้างอิงเท่านั้น โปรดยืนยันวัตถุดิบกับร้านอาหารโดยตรง โดยเฉพาะกรณีแพ้รุนแรง_",
        "vi": "\n\n_⚠️ Phân tích do AI tạo, chỉ mang tính tham khảo. Luôn xác nhận nguyên liệu với nhà hàng, đặc biệt với dị ứng nghiêm trọng._",
        "it": "\n\n_⚠️ Analisi generata da IA, solo riferimento. Conferma sempre gli ingredienti con il ristorante, specialmente per allergie gravi._",
        "pt": "\n\n_⚠️ Análise gerada por IA, apenas referência. Confirme sempre os ingredientes com o restaurante, especialmente em alergias graves._",
        "nl": "\n\n_⚠️ AI-gegenereerde analyse, alleen ter referentie. Bevestig ingrediënten altijd bij het restaurant, vooral bij ernstige allergieën._",
        "pl": "\n\n_⚠️ Analiza wygenerowana przez AI, tylko pomocniczo. Zawsze potwierdź składniki w restauracji, zwłaszcza przy poważnych alergiach._",
        "sv": "\n\n_⚠️ AI-genererad analys, endast referens. Bekräfta alltid ingredienser med restaurangen, särskilt vid allvarliga allergier._",
        "da": "\n\n_⚠️ AI-genereret analyse, kun til reference. Bekræft altid ingredienser med restauranten, især ved alvorlige allergier._",
        "no": "\n\n_⚠️ KI-generert analyse, kun for referanse. Bekreft alltid ingredienser med restauranten, spesielt ved alvorlige allergier._",
        "fi": "\n\n_⚠️ Tekoälyn tuottama analyysi, vain viitteeksi. Vahvista aina ainekset ravintolasta, etenkin vakavissa allergioissa._",
        "cs": "\n\n_⚠️ Analýzu vytvořila AI, pouze pro referenci. Při vážných alergiích vždy ověřte ingredience v restauraci._",
        "hu": "\n\n_⚠️ AI által generált elemzés, csak tájékoztató jellegű. Súlyos allergia esetén mindig egyeztessen az étteremmel._",
        "el": "\n\n_⚠️ Η ανάλυση δημιουργήθηκε από AI, μόνο για αναφορά. Επιβεβαιώστε πάντα τα συστατικά με το εστιατόριο, ειδικά για σοβαρές αλλεργίες._",
        "tr": "\n\n_⚠️ AI tarafından oluşturulan analiz, sadece referans amaçlıdır. Ciddi alerjilerde malzemeleri restoranla doğrulayın._",
        "uk": "\n\n_⚠️ Аналіз згенеровано ШІ, лише для довідки. Завжди підтверджуйте інгредієнти в ресторані, особливо при серйозних алергіях._",
        "ar": "\n\n_⚠️ هذا التحليل بواسطة الذكاء الاصطناعي للمرجع فقط. أكد المكونات مع المطعم، خاصة عند الحساسية الشديدة._",
        "he": "\n\n_⚠️ הניתוח נוצר על ידי AI לעיון בלבד. תמיד אמת את המרכיבים מול המסעדה, במיוחד לאלרגיות חמורות._",
        "hi": "\n\n_⚠️ यह विश्लेषण AI द्वारा बनाया गया है, केवल संदर्भ के लिए। गंभीर एलर्जी होने पर हमेशा रेस्टोरेंट से सामग्री की पुष्टि करें।_",
        "tl": "\n\n_⚠️ Ang pagsusuri ay AI-generated, para sa sanggunian lamang. Laging kumpirmahin sa restawran, lalo sa malubhang allergy._",
    },

    "help": {
        "en": "📖 *Help*\n\n_Current settings_\n• Allergens: {allergens}\n• Language: `{lang_code}` | Currency: `{currency}`\n• Today: {remaining}/{limit} left\n\n_Commands_\n• `allergy: peanuts, shrimp` — set allergens\n• `lang: en` — switch language\n• `currency: USD` — set home currency\n• `order 1,3` — ordering phrases (after menu photo)\n• `delete: all` — delete all data\n\n_Supported languages_\n{supported}",
        "zh": "📖 *帮助菜单*\n\n_当前设置_\n• 过敏原: {allergens}\n• 语言: `{lang_code}` | 货币: `{currency}`\n• 今日剩余: {remaining}/{limit}\n\n_指令列表_\n• `allergy: 花生, 虾` — 设置过敏原\n• `lang: en` — 切换语言\n• `currency: CNY` — 设置本币\n• `order 1,3` — 获取点餐话术（菜单照片后）\n• `delete: all` — 删除所有数据\n\n_支持语言_\n{supported}",
        "zh-tw": "📖 *幫助選單*\n\n_目前設定_\n• 過敏原: {allergens}\n• 語言: `{lang_code}` | 貨幣: `{currency}`\n• 今日剩餘: {remaining}/{limit}\n\n_指令列表_\n• `allergy: 花生, 蝦` — 設定過敏原\n• `lang: en` — 切換語言\n• `currency: TWD` — 設定本幣\n• `order 1,3` — 取得點餐話術（菜單照片後）\n• `delete: all` — 刪除所有資料\n\n_支援語言_\n{supported}",
        "ja": "📖 *ヘルプ*\n\n_現在の設定_\n• アレルゲン: {allergens}\n• 言語: `{lang_code}` | 通貨: `{currency}`\n• 本日残り: {remaining}/{limit}\n\n_コマンド_\n• `allergy: ピーナッツ, エビ` — アレルゲン設定\n• `lang: en` — 言語切替\n• `currency: JPY` — 通貨設定\n• `order 1,3` — 注文フレーズ（メニュー写真後）\n• `delete: all` — 全データ削除\n\n_対応言語_\n{supported}",
        "ko": "📖 *도움말*\n\n_현재 설정_\n• 알레르기: {allergens}\n• 언어: `{lang_code}` | 통화: `{currency}`\n• 오늘 남음: {remaining}/{limit}\n\n_명령어_\n• `allergy: 땅콩, 새우` — 알레르기 설정\n• `lang: en` — 언어 전환\n• `currency: KRW` — 통화 설정\n• `order 1,3` — 주문 문장 (메뉴 사진 후)\n• `delete: all` — 모든 데이터 삭제\n\n_지원 언어_\n{supported}",
        "es": "📖 *Ayuda*\n\n_Ajustes actuales_\n• Alérgenos: {allergens}\n• Idioma: `{lang_code}` | Moneda: `{currency}`\n• Hoy queda: {remaining}/{limit}\n\n_Comandos_\n• `allergy: cacahuetes, camarones` — registrar alérgenos\n• `lang: en` — cambiar idioma\n• `currency: EUR` — moneda\n• `order 1,3` — frases para pedir (tras foto)\n• `delete: all` — borrar todos los datos\n\n_Idiomas soportados_\n{supported}",
        "de": "📖 *Hilfe*\n\n_Aktuelle Einstellungen_\n• Allergene: {allergens}\n• Sprache: `{lang_code}` | Währung: `{currency}`\n• Heute übrig: {remaining}/{limit}\n\n_Befehle_\n• `allergy: Erdnüsse, Garnelen` — Allergene\n• `lang: en` — Sprache wechseln\n• `currency: EUR` — Währung\n• `order 1,3` — Bestellsätze (nach Menüfoto)\n• `delete: all` — alle Daten löschen\n\n_Unterstützte Sprachen_\n{supported}",
        "fr": "📖 *Aide*\n\n_Réglages actuels_\n• Allergènes : {allergens}\n• Langue : `{lang_code}` | Devise : `{currency}`\n• Reste aujourd'hui : {remaining}/{limit}\n\n_Commandes_\n• `allergy: arachides, crevettes` — allergènes\n• `lang: en` — changer de langue\n• `currency: EUR` — devise\n• `order 1,3` — phrases pour commander (après photo)\n• `delete: all` — supprimer toutes les données\n\n_Langues supportées_\n{supported}",
        "ru": "📖 *Помощь*\n\n_Текущие настройки_\n• Аллергены: {allergens}\n• Язык: `{lang_code}` | Валюта: `{currency}`\n• Сегодня осталось: {remaining}/{limit}\n\n_Команды_\n• `allergy: арахис, креветки` — аллергены\n• `lang: en` — сменить язык\n• `currency: RUB` — валюта\n• `order 1,3` — фразы для заказа (после фото)\n• `delete: all` — удалить все данные\n\n_Поддерживаемые языки_\n{supported}",
        "it": "📖 *Aiuto*\n\n_Impostazioni attuali_\n• Allergeni: {allergens}\n• Lingua: `{lang_code}` | Valuta: `{currency}`\n• Oggi rimasti: {remaining}/{limit}\n\n_Comandi_\n• `allergy: arachidi, gamberi` — allergeni\n• `lang: en` — cambia lingua\n• `currency: EUR` — valuta\n• `order 1,3` — frasi per ordinare (dopo foto)\n• `delete: all` — elimina tutti i dati\n\n_Lingue supportate_\n{supported}",
        "pt": "📖 *Ajuda*\n\n_Configurações atuais_\n• Alérgenos: {allergens}\n• Idioma: `{lang_code}` | Moeda: `{currency}`\n• Hoje restam: {remaining}/{limit}\n\n_Comandos_\n• `allergy: amendoim, camarão` — alérgenos\n• `lang: en` — mudar idioma\n• `currency: BRL` — moeda\n• `order 1,3` — frases para pedir (após foto)\n• `delete: all` — excluir todos os dados\n\n_Idiomas suportados_\n{supported}",
        "nl": "📖 *Help*\n\n_Huidige instellingen_\n• Allergenen: {allergens}\n• Taal: `{lang_code}` | Valuta: `{currency}`\n• Vandaag over: {remaining}/{limit}\n\n_Commando's_\n• `allergy: pinda's, garnalen` — allergenen\n• `lang: en` — taal wijzigen\n• `currency: EUR` — valuta\n• `order 1,3` — bestelzinnen (na menufoto)\n• `delete: all` — alle gegevens verwijderen\n\n_Ondersteunde talen_\n{supported}",
        "pl": "📖 *Pomoc*\n\n_Aktualne ustawienia_\n• Alergeny: {allergens}\n• Język: `{lang_code}` | Waluta: `{currency}`\n• Dziś zostało: {remaining}/{limit}\n\n_Polecenia_\n• `allergy: orzeszki, krewetki` — alergeny\n• `lang: en` — zmień język\n• `currency: PLN` — waluta\n• `order 1,3` — zdania do zamówienia (po zdjęciu)\n• `delete: all` — usuń wszystkie dane\n\n_Obsługiwane języki_\n{supported}",
        "sv": "📖 *Hjälp*\n\n_Aktuella inställningar_\n• Allergener: {allergens}\n• Språk: `{lang_code}` | Valuta: `{currency}`\n• Kvar idag: {remaining}/{limit}\n\n_Kommandon_\n• `allergy: jordnötter, räkor` — allergener\n• `lang: en` — byt språk\n• `currency: SEK` — valuta\n• `order 1,3` — beställningsfraser (efter foto)\n• `delete: all` — radera all data\n\n_Språk som stöds_\n{supported}",
        "da": "📖 *Hjælp*\n\n_Aktuelle indstillinger_\n• Allergener: {allergens}\n• Sprog: `{lang_code}` | Valuta: `{currency}`\n• Tilbage i dag: {remaining}/{limit}\n\n_Kommandoer_\n• `allergy: jordnødder, rejer` — allergener\n• `lang: en` — skift sprog\n• `currency: DKK` — valuta\n• `order 1,3` — bestillingsfraser (efter foto)\n• `delete: all` — slet alle data\n\n_Understøttede sprog_\n{supported}",
        "no": "📖 *Hjelp*\n\n_Gjeldende innstillinger_\n• Allergener: {allergens}\n• Språk: `{lang_code}` | Valuta: `{currency}`\n• Igjen i dag: {remaining}/{limit}\n\n_Kommandoer_\n• `allergy: peanøtter, reker` — allergener\n• `lang: en` — bytt språk\n• `currency: NOK` — valuta\n• `order 1,3` — bestillingsfraser (etter foto)\n• `delete: all` — slett alle data\n\n_Støttede språk_\n{supported}",
        "fi": "📖 *Apu*\n\n_Nykyiset asetukset_\n• Allergeenit: {allergens}\n• Kieli: `{lang_code}` | Valuutta: `{currency}`\n• Tänään jäljellä: {remaining}/{limit}\n\n_Komennot_\n• `allergy: maapähkinät, katkaravut` — allergeenit\n• `lang: en` — vaihda kieli\n• `currency: EUR` — valuutta\n• `order 1,3` — tilausfraasit (kuvan jälkeen)\n• `delete: all` — poista kaikki tiedot\n\n_Tuetut kielet_\n{supported}",
        "cs": "📖 *Nápověda*\n\n_Aktuální nastavení_\n• Alergeny: {allergens}\n• Jazyk: `{lang_code}` | Měna: `{currency}`\n• Dnes zbývá: {remaining}/{limit}\n\n_Příkazy_\n• `allergy: arašídy, krevety` — alergeny\n• `lang: en` — změnit jazyk\n• `currency: CZK` — měna\n• `order 1,3` — fráze pro objednání (po fotce)\n• `delete: all` — smazat všechna data\n\n_Podporované jazyky_\n{supported}",
        "hu": "📖 *Súgó*\n\n_Jelenlegi beállítások_\n• Allergének: {allergens}\n• Nyelv: `{lang_code}` | Pénznem: `{currency}`\n• Ma maradt: {remaining}/{limit}\n\n_Parancsok_\n• `allergy: földimogyoró, garnélarák` — allergének\n• `lang: en` — nyelv váltása\n• `currency: HUF` — pénznem\n• `order 1,3` — rendelési mondatok (fotó után)\n• `delete: all` — minden adat törlése\n\n_Támogatott nyelvek_\n{supported}",
        "el": "📖 *Βοήθεια*\n\n_Τρέχουσες ρυθμίσεις_\n• Αλλεργιογόνα: {allergens}\n• Γλώσσα: `{lang_code}` | Νόμισμα: `{currency}`\n• Σήμερα απομένουν: {remaining}/{limit}\n\n_Εντολές_\n• `allergy: φιστίκια, γαρίδες` — αλλεργιογόνα\n• `lang: en` — αλλαγή γλώσσας\n• `currency: EUR` — νόμισμα\n• `order 1,3` — φράσεις παραγγελίας (μετά τη φωτογραφία)\n• `delete: all` — διαγραφή όλων των δεδομένων\n\n_Υποστηριζόμενες γλώσσες_\n{supported}",
        "tr": "📖 *Yardım*\n\n_Mevcut ayarlar_\n• Alerjenler: {allergens}\n• Dil: `{lang_code}` | Para Birimi: `{currency}`\n• Bugün kalan: {remaining}/{limit}\n\n_Komutlar_\n• `allergy: yer fıstığı, karides` — alerjenler\n• `lang: en` — dil değiştir\n• `currency: TRY` — para birimi\n• `order 1,3` — sipariş cümleleri (fotoğraf sonrası)\n• `delete: all` — tüm verileri sil\n\n_Desteklenen diller_\n{supported}",
        "uk": "📖 *Допомога*\n\n_Поточні налаштування_\n• Алергени: {allergens}\n• Мова: `{lang_code}` | Валюта: `{currency}`\n• Сьогодні залишилось: {remaining}/{limit}\n\n_Команди_\n• `allergy: арахіс, креветки` — алергени\n• `lang: en` — змінити мову\n• `currency: UAH` — валюта\n• `order 1,3` — фрази для замовлення (після фото)\n• `delete: all` — видалити всі дані\n\n_Підтримувані мови_\n{supported}",
        "ar": "📖 *مساعدة*\n\n_الإعدادات الحالية_\n• مسببات الحساسية: {allergens}\n• اللغة: `{lang_code}` | العملة: `{currency}`\n• المتبقي اليوم: {remaining}/{limit}\n\n_الأوامر_\n• `allergy: فول سوداني, جمبري` — مسببات الحساسية\n• `lang: en` — تغيير اللغة\n• `currency: SAR` — العملة\n• `order 1,3` — عبارات الطلب (بعد الصورة)\n• `delete: all` — حذف جميع البيانات\n\n_اللغات المدعومة_\n{supported}",
        "he": "📖 *עזרה*\n\n_הגדרות נוכחיות_\n• אלרגנים: {allergens}\n• שפה: `{lang_code}` | מטבע: `{currency}`\n• נשאר היום: {remaining}/{limit}\n\n_פקודות_\n• `allergy: בוטנים, שרימפס` — אלרגנים\n• `lang: en` — החלפת שפה\n• `currency: ILS` — מטבע\n• `order 1,3` — משפטי הזמנה (לאחר תמונה)\n• `delete: all` — מחיקת כל הנתונים\n\n_שפות נתמכות_\n{supported}",
        "hi": "📖 *सहायता*\n\n_वर्तमान सेटिंग्स_\n• एलर्जेन: {allergens}\n• भाषा: `{lang_code}` | मुद्रा: `{currency}`\n• आज शेष: {remaining}/{limit}\n\n_कमांड_\n• `allergy: मूंगफली, झींगा` — एलर्जेन सेट करें\n• `lang: en` — भाषा बदलें\n• `currency: INR` — मुद्रा\n• `order 1,3` — ऑर्डर वाक्य (मेनू फोटो के बाद)\n• `delete: all` — सारा डेटा हटाएँ\n\n_समर्थित भाषाएँ_\n{supported}",
        "vi": "📖 *Trợ giúp*\n\n_Cài đặt hiện tại_\n• Dị ứng: {allergens}\n• Ngôn ngữ: `{lang_code}` | Tiền tệ: `{currency}`\n• Hôm nay còn: {remaining}/{limit}\n\n_Lệnh_\n• `allergy: đậu phộng, tôm` — dị ứng\n• `lang: en` — đổi ngôn ngữ\n• `currency: VND` — tiền tệ\n• `order 1,3` — câu gọi món (sau ảnh menu)\n• `delete: all` — xóa toàn bộ dữ liệu\n\n_Ngôn ngữ hỗ trợ_\n{supported}",
        "th": "📖 *ความช่วยเหลือ*\n\n_การตั้งค่าปัจจุบัน_\n• สารก่อภูมิแพ้: {allergens}\n• ภาษา: `{lang_code}` | สกุลเงิน: `{currency}`\n• วันนี้เหลือ: {remaining}/{limit}\n\n_คำสั่ง_\n• `allergy: ถั่วลิสง, กุ้ง` — สารก่อภูมิแพ้\n• `lang: en` — เปลี่ยนภาษา\n• `currency: THB` — สกุลเงิน\n• `order 1,3` — ประโยคสั่งอาหาร (หลังถ่ายเมนู)\n• `delete: all` — ลบข้อมูลทั้งหมด\n\n_ภาษาที่รองรับ_\n{supported}",
        "id": "📖 *Bantuan*\n\n_Pengaturan saat ini_\n• Alergen: {allergens}\n• Bahasa: `{lang_code}` | Mata Uang: `{currency}`\n• Sisa hari ini: {remaining}/{limit}\n\n_Perintah_\n• `allergy: kacang, udang` — alergen\n• `lang: en` — ganti bahasa\n• `currency: IDR` — mata uang\n• `order 1,3` — kalimat pesan (setelah foto menu)\n• `delete: all` — hapus semua data\n\n_Bahasa yang didukung_\n{supported}",
        "ms": "📖 *Bantuan*\n\n_Tetapan semasa_\n• Alergen: {allergens}\n• Bahasa: `{lang_code}` | Mata Wang: `{currency}`\n• Baki hari ini: {remaining}/{limit}\n\n_Arahan_\n• `allergy: kacang, udang` — alergen\n• `lang: en` — tukar bahasa\n• `currency: MYR` — mata wang\n• `order 1,3` — ayat pesanan (selepas foto menu)\n• `delete: all` — padam semua data\n\n_Bahasa yang disokong_\n{supported}",
        "tl": "📖 *Tulong*\n\n_Kasalukuyang setting_\n• Allergens: {allergens}\n• Wika: `{lang_code}` | Pera: `{currency}`\n• Natitira ngayon: {remaining}/{limit}\n\n_Mga Utos_\n• `allergy: mani, hipon` — allergens\n• `lang: en` — palitan ang wika\n• `currency: PHP` — pera\n• `order 1,3` — pang-order na parirala (pagkatapos ng menu photo)\n• `delete: all` — burahin lahat ng data\n\n_Mga sinusuportahang wika_\n{supported}",
    },

    "help_hint": {
        "en": "\n_💡 Send `help` for full reference_",
        "zh": "\n_💡 发送 `help` 查看完整帮助_",
        "zh-tw": "\n_💡 傳送 `help` 查看完整說明_",
        "ja": "\n_💡 `help` でフルリファレンスを表示_",
        "ko": "\n_💡 `help` 입력하면 전체 도움말 표시_",
        "es": "\n_💡 Envía `help` para ver la guía completa_",
        "de": "\n_💡 Sende `help` für die vollständige Referenz_",
        "fr": "\n_💡 Envoyez `help` pour la référence complète_",
        "ru": "\n_💡 Отправьте `help` для полной справки_",
        "it": "\n_💡 Invia `help` per la guida completa_",
        "pt": "\n_💡 Envie `help` para a referência completa_",
        "nl": "\n_💡 Stuur `help` voor de volledige handleiding_",
        "pl": "\n_💡 Wyślij `help` aby zobaczyć pełną pomoc_",
        "sv": "\n_💡 Skicka `help` för fullständig referens_",
        "da": "\n_💡 Send `help` for fuld reference_",
        "no": "\n_💡 Send `help` for full referanse_",
        "fi": "\n_💡 Lähetä `help` saadaksesi täydellisen ohjeen_",
        "cs": "\n_💡 Pošlete `help` pro úplnou nápovědu_",
        "hu": "\n_💡 Küldje el: `help` a teljes súgóért_",
        "el": "\n_💡 Στείλτε `help` για πλήρη αναφορά_",
        "tr": "\n_💡 Tüm referans için `help` gönderin_",
        "uk": "\n_💡 Надішліть `help` для повної довідки_",
        "ar": "\n_💡 أرسل `help` للمرجع الكامل_",
        "he": "\n_💡 שלח `help` להפניה מלאה_",
        "hi": "\n_💡 पूरी सहायता के लिए `help` भेजें_",
        "vi": "\n_💡 Gửi `help` để xem hướng dẫn đầy đủ_",
        "th": "\n_💡 ส่ง `help` เพื่อดูคู่มือฉบับเต็ม_",
        "id": "\n_💡 Kirim `help` untuk panduan lengkap_",
        "ms": "\n_💡 Hantar `help` untuk panduan penuh_",
        "tl": "\n_💡 Magpadala ng `help` para sa buong gabay_",
    },

    "photo_tips_full": {
        "en": "\n\n📷 *Photo Tips for Best Results*\n- Capture the *full page*, not just one corner\n- For multi-page menus, send *each page separately*\n- Ensure *good lighting* and clear text\n- Hold the camera *straight* on the menu\n- *Avoid glare* on laminated menus (tilt slightly)\n- Don't let fingers / dishes / shadows cover dish names",
        "zh": "\n\n📷 *拍出好菜单的小技巧*\n- 拍 *整页* 菜单，不要只拍一角\n- 多页菜单请 *分别拍多张* 发过来\n- 光线充足，文字 *清晰可读*\n- 角度尽量 *正对* 菜单,避免透视变形\n- 覆膜菜单注意 *避免反光*（侧一点拍）\n- 别让手指 / 餐具 / 阴影遮住菜名",
        "zh-tw": "\n\n📷 *拍出好菜單的小技巧*\n- 拍 *整頁* 菜單，不要只拍一角\n- 多頁菜單請 *分別拍多張* 傳過來\n- 光線充足，文字 *清晰可讀*\n- 角度盡量 *正對* 菜單，避免透視變形\n- 覆膜菜單注意 *避免反光*（側一點拍）\n- 別讓手指 / 餐具 / 陰影遮住菜名",
        "ja": "\n\n📷 *メニュー撮影のコツ*\n- メニューは *全ページ* を撮影、一部だけNG\n- 複数ページは *1枚ずつ* 送ってください\n- *明るい場所* で文字をはっきり\n- メニューに *正対* して撮影（傾けない）\n- ラミネート加工は *反射に注意*（少し角度をつける）\n- 指 / 食器 / 影で料理名を隠さない",
        "ko": "\n\n📷 *메뉴 사진 잘 찍는 팁*\n- *전체 페이지* 를 촬영, 일부만 찍지 마세요\n- 여러 페이지면 *각각 따로* 보내주세요\n- *밝은 곳* 에서 글자가 선명하게\n- 카메라를 메뉴와 *수직* 으로\n- 코팅 메뉴는 *반사 주의*（살짝 비스듬히）\n- 손가락 / 식기 / 그림자로 음식명 가리지 않기",
        "es": "\n\n📷 *Consejos para una buena foto*\n- Captura la *página completa*, no solo una esquina\n- Para menús de varias páginas, envía *cada página por separado*\n- Asegúrate de tener *buena iluminación* y texto legible\n- Mantén la cámara *recta* sobre el menú\n- *Evita reflejos* en menús plastificados (inclínalo un poco)\n- No cubras los nombres con dedos / platos / sombras",
        "de": "\n\n📷 *Foto-Tipps für beste Ergebnisse*\n- Fotografiere die *ganze Seite*, nicht nur eine Ecke\n- Bei mehrseitigen Menüs, sende *jede Seite einzeln*\n- Achte auf *gute Beleuchtung* und lesbaren Text\n- Halte die Kamera *gerade* über dem Menü\n- *Vermeide Reflexionen* bei laminierten Menüs (leicht kippen)\n- Keine Finger / Geschirr / Schatten über den Gerichtnamen",
        "fr": "\n\n📷 *Conseils photo pour de bons résultats*\n- Capturez la *page entière*, pas juste un coin\n- Pour les menus multipages, envoyez *chaque page séparément*\n- Assurez-vous d'avoir un *bon éclairage* et un texte lisible\n- Tenez l'appareil *droit* au-dessus du menu\n- *Évitez les reflets* sur les menus plastifiés (inclinez légèrement)\n- Ne laissez pas doigts / plats / ombres couvrir les noms",
        "ru": "\n\n📷 *Советы по фото меню*\n- Снимайте *всю страницу*, а не только угол\n- Для многостраничных меню — *каждая страница отдельно*\n- Обеспечьте *хорошее освещение* и чёткий текст\n- Держите камеру *прямо* над меню\n- *Избегайте бликов* на ламинированных меню (наклоните слегка)\n- Не закрывайте названия пальцами / посудой / тенями",
        "it": "\n\n📷 *Consigli foto per buoni risultati*\n- Inquadra la *pagina intera*, non solo un angolo\n- Per menu con più pagine, invia *ogni pagina separatamente*\n- Assicurati di avere *buona illuminazione* e testo chiaro\n- Tieni la fotocamera *dritta* sul menu\n- *Evita riflessi* sui menu plastificati (inclina leggermente)\n- Non coprire i nomi con dita / piatti / ombre",
        "pt": "\n\n📷 *Dicas para boas fotos do menu*\n- Capture a *página inteira*, não só um canto\n- Para menus de várias páginas, envie *cada página separadamente*\n- Garanta *boa iluminação* e texto legível\n- Mantenha a câmera *reta* sobre o menu\n- *Evite reflexos* em menus plastificados (incline um pouco)\n- Não cubra os nomes com dedos / pratos / sombras",
        "nl": "\n\n📷 *Foto-tips voor de beste resultaten*\n- Fotografeer de *hele pagina*, niet alleen een hoek\n- Stuur bij meerdere pagina's *elke pagina apart*\n- Zorg voor *goede belichting* en leesbare tekst\n- Houd de camera *recht* boven het menu\n- *Vermijd weerspiegeling* bij gelamineerde menu's (iets schuin houden)\n- Geen vingers / borden / schaduwen over de namen",
        "pl": "\n\n📷 *Wskazówki fotograficzne*\n- Sfotografuj *całą stronę*, nie tylko róg\n- Przy menu wielostronicowym, wyślij *każdą stronę osobno*\n- Zadbaj o *dobre oświetlenie* i czytelny tekst\n- Trzymaj aparat *prosto* nad menu\n- *Unikaj odbić* na laminowanych menu (przechyl lekko)\n- Nie zasłaniaj nazw palcami / naczyniami / cieniem",
        "sv": "\n\n📷 *Fototips för bästa resultat*\n- Fota *hela sidan*, inte bara ett hörn\n- Vid flersidiga menyer, skicka *varje sida separat*\n- Säkerställ *bra ljus* och tydlig text\n- Håll kameran *rakt* över menyn\n- *Undvik reflexer* på laminerade menyer (luta lite)\n- Låt inte fingrar / tallrikar / skuggor täcka namn",
        "da": "\n\n📷 *Fototips til de bedste resultater*\n- Tag billede af *hele siden*, ikke kun et hjørne\n- Ved menuer på flere sider, send *hver side separat*\n- Sørg for *godt lys* og tydelig tekst\n- Hold kameraet *lige* over menuen\n- *Undgå reflekser* på laminerede menuer (vip lidt)\n- Lad ikke fingre / tallerkener / skygger dække navnene",
        "no": "\n\n📷 *Fototips for best resultat*\n- Ta bilde av *hele siden*, ikke bare et hjørne\n- Ved flersidige menyer, send *hver side hver for seg*\n- Sørg for *godt lys* og tydelig tekst\n- Hold kameraet *rett* over menyen\n- *Unngå refleksjoner* på laminerte menyer (vipp litt)\n- La ikke fingre / tallerkener / skygger dekke navnene",
        "fi": "\n\n📷 *Kuvausvinkit parhaaseen tulokseen*\n- Kuvaa *koko sivu*, ei vain kulmaa\n- Monisivuisissa menuissa, lähetä *jokainen sivu erikseen*\n- Varmista *hyvä valaistus* ja selkeä teksti\n- Pidä kamera *suorassa* menun yllä\n- *Vältä heijastuksia* laminoiduissa menuissa (kallista hieman)\n- Sormet / astiat / varjot eivät saa peittää nimiä",
        "cs": "\n\n📷 *Tipy pro nejlepší fotky*\n- Vyfotografujte *celou stránku*, ne jen roh\n- U vícestránkových menu pošlete *každou stránku zvlášť*\n- Zajistěte *dobré osvětlení* a čitelný text\n- Držte fotoaparát *rovně* nad menu\n- *Vyhněte se odleskům* u laminovaných menu (mírně nakloňte)\n- Prsty / nádobí / stíny ať nezakrývají názvy",
        "hu": "\n\n📷 *Fotózási tippek a legjobb eredményhez*\n- Fotózd le a *teljes oldalt*, ne csak egy sarkot\n- Több oldalas menünél, küldd *minden oldalt külön*\n- Biztosíts *jó megvilágítást* és olvasható szöveget\n- Tartsd a kamerát *egyenesen* a menü felett\n- *Kerüld a tükröződést* laminált menüknél (kicsit döntsd)\n- Ne takarják ujjak / tányérok / árnyékok a neveket",
        "el": "\n\n📷 *Συμβουλές φωτογραφίας μενού*\n- Τραβήξτε *όλη τη σελίδα*, όχι μόνο μια γωνία\n- Σε μενού πολλών σελίδων, στείλτε *κάθε σελίδα ξεχωριστά*\n- Διασφαλίστε *καλό φωτισμό* και ευανάγνωστο κείμενο\n- Κρατήστε την κάμερα *ίσια* πάνω από το μενού\n- *Αποφύγετε αντανακλάσεις* σε πλαστικοποιημένα μενού (γείρτε ελαφρώς)\n- Μην καλύπτετε τα ονόματα με δάχτυλα / πιάτα / σκιές",
        "tr": "\n\n📷 *En İyi Sonuç için Fotoğraf İpuçları*\n- *Tam sayfayı* çekin, sadece bir köşeyi değil\n- Çok sayfalı menülerde *her sayfayı ayrı ayrı* gönderin\n- *İyi aydınlatma* ve okunaklı metin sağlayın\n- Kamerayı menüye *dik* tutun\n- Laminantlı menülerde *parlama önleyin* (hafif eğin)\n- Parmaklar / tabaklar / gölgeler isimleri kapatmasın",
        "uk": "\n\n📷 *Поради для фото меню*\n- Фотографуйте *всю сторінку*, не лише кут\n- Для багатосторінкових меню, надсилайте *кожну сторінку окремо*\n- Забезпечте *гарне освітлення* і чіткий текст\n- Тримайте камеру *прямо* над меню\n- *Уникайте відблисків* на ламінованих меню (нахиліть трохи)\n- Не закривайте назви пальцями / посудом / тінями",
        "ar": "\n\n📷 *نصائح للحصول على أفضل صورة*\n- التقط *الصفحة كاملة*، وليس زاوية واحدة فقط\n- لقوائم متعددة الصفحات، أرسل *كل صفحة على حدة*\n- تأكد من *إضاءة جيدة* ونص واضح\n- أمسك الكاميرا *مستقيمة* فوق القائمة\n- *تجنب الانعكاسات* في القوائم المغلفة (أمل قليلاً)\n- لا تغطِّ الأسماء بالأصابع / الأطباق / الظلال",
        "he": "\n\n📷 *טיפים לצילום תפריט*\n- צלם את *העמוד המלא*, לא רק פינה\n- בתפריטים מרובי עמודים, שלח *כל עמוד בנפרד*\n- ודא *תאורה טובה* וטקסט קריא\n- החזק את המצלמה *ישר* מעל התפריט\n- *הימנע מהשתקפויות* בתפריטים מצופים (הטה מעט)\n- אל תכסה שמות באצבעות / כלים / צללים",
        "hi": "\n\n📷 *बेहतर तस्वीर के लिए सुझाव*\n- *पूरा पेज* कैप्चर करें, सिर्फ कोना नहीं\n- कई पन्नों के मेनू के लिए *हर पेज अलग-अलग* भेजें\n- *अच्छी रोशनी* और साफ टेक्स्ट सुनिश्चित करें\n- कैमरा मेनू पर *सीधा* रखें\n- लैमिनेटेड मेनू पर *चमक से बचें* (थोड़ा झुकाएं)\n- उंगलियां / बर्तन / छाया नाम न ढकें",
        "vi": "\n\n📷 *Mẹo chụp ảnh thực đơn*\n- Chụp *toàn bộ trang*, không chỉ góc\n- Với thực đơn nhiều trang, gửi *từng trang riêng*\n- Đảm bảo *ánh sáng tốt* và chữ rõ ràng\n- Giữ máy ảnh *thẳng* trên thực đơn\n- *Tránh phản chiếu* ở thực đơn cán nilon (nghiêng nhẹ)\n- Đừng để ngón tay / đĩa / bóng che tên món",
        "th": "\n\n📷 *เคล็ดลับถ่ายเมนูให้ดี*\n- ถ่าย *ทั้งหน้า* ไม่ใช่แค่มุมเดียว\n- เมนูหลายหน้า ส่ง *ทีละหน้า* แยกกัน\n- *แสงสว่างเพียงพอ* และตัวอักษรชัด\n- ถือกล้อง *ตรง* เหนือเมนู\n- เมนูเคลือบพลาสติก *เลี่ยงแสงสะท้อน* (เอียงนิด)\n- อย่าให้นิ้ว / จาน / เงา บังชื่ออาหาร",
        "id": "\n\n📷 *Tips Foto Menu yang Bagus*\n- Foto *seluruh halaman*, bukan hanya sudut\n- Untuk menu banyak halaman, kirim *setiap halaman terpisah*\n- Pastikan *pencahayaan baik* dan teks jelas\n- Pegang kamera *lurus* di atas menu\n- *Hindari pantulan* pada menu laminating (miringkan sedikit)\n- Jangan tutupi nama dengan jari / piring / bayangan",
        "ms": "\n\n📷 *Tip Foto Menu Terbaik*\n- Tangkap *seluruh halaman*, bukan hanya sudut\n- Untuk menu berbilang halaman, hantar *setiap halaman berasingan*\n- Pastikan *pencahayaan baik* dan teks jelas\n- Pegang kamera *lurus* di atas menu\n- *Elakkan pantulan* pada menu berlamina (condongkan sedikit)\n- Jangan tutup nama dengan jari / pinggan / bayang",
        "tl": "\n\n📷 *Mga Tip sa Pagkuha ng Litrato ng Menu*\n- Kunan ang *buong pahina*, hindi lamang sulok\n- Sa maraming pahinang menu, ipadala *bawat pahina nang hiwalay*\n- Siguraduhing *maayos ang ilaw* at malinaw ang text\n- Panatilihing *tuwid* ang camera sa ibabaw ng menu\n- *Iwasan ang glare* sa laminadong menu (ikiling nang konti)\n- Huwag takpan ang pangalan ng daliri / plato / anino",
    },

    "photo_tips_short": {
        "en": "\n_💡 Photo tip: full page · good light · avoid glare_",
        "zh": "\n_💡 拍照小贴士：整页 · 光线足 · 避免反光_",
        "zh-tw": "\n_💡 拍照小貼士：整頁 · 光線足 · 避免反光_",
        "ja": "\n_💡 撮影のコツ：全ページ · 明るく · 反射回避_",
        "ko": "\n_💡 촬영 팁: 전체 페이지 · 밝은 빛 · 반사 주의_",
        "es": "\n_💡 Foto: página completa · buena luz · sin reflejos_",
        "de": "\n_💡 Foto-Tipp: ganze Seite · gutes Licht · keine Reflexe_",
        "fr": "\n_💡 Photo : page entière · bonne lumière · sans reflet_",
        "ru": "\n_💡 Фото: вся страница · хороший свет · без бликов_",
        "it": "\n_💡 Foto: pagina intera · buona luce · niente riflessi_",
        "pt": "\n_💡 Foto: página inteira · boa luz · sem reflexos_",
        "nl": "\n_💡 Foto: hele pagina · goed licht · geen weerspiegeling_",
        "pl": "\n_💡 Foto: cała strona · dobre światło · bez odbić_",
        "sv": "\n_💡 Foto: hela sidan · bra ljus · inga reflexer_",
        "da": "\n_💡 Foto: hele siden · godt lys · ingen reflekser_",
        "no": "\n_💡 Foto: hele siden · godt lys · ingen refleks_",
        "fi": "\n_💡 Kuva: koko sivu · hyvä valo · ei heijastuksia_",
        "cs": "\n_💡 Foto: celá strana · dobré světlo · bez odlesků_",
        "hu": "\n_💡 Fotó: teljes oldal · jó fény · tükröződés nélkül_",
        "el": "\n_💡 Φωτό: όλη η σελίδα · καλό φως · χωρίς αντανακλάσεις_",
        "tr": "\n_💡 Foto: tam sayfa · iyi ışık · parlama yok_",
        "uk": "\n_💡 Фото: вся сторінка · гарне світло · без відблисків_",
        "ar": "\n_💡 الصورة: صفحة كاملة · إضاءة جيدة · بدون انعكاسات_",
        "he": "\n_💡 צילום: עמוד מלא · אור טוב · ללא השתקפויות_",
        "hi": "\n_💡 फोटो: पूरा पेज · अच्छी रोशनी · चमक से बचें_",
        "vi": "\n_💡 Ảnh: cả trang · đủ sáng · tránh phản chiếu_",
        "th": "\n_💡 ถ่ายภาพ: เต็มหน้า · แสงพอ · เลี่ยงแสงสะท้อน_",
        "id": "\n_💡 Foto: halaman penuh · cahaya cukup · hindari pantulan_",
        "ms": "\n_💡 Foto: halaman penuh · cahaya cukup · elak pantulan_",
        "tl": "\n_💡 Litrato: buong pahina · sapat na ilaw · walang glare_",
    },

    "generating_lore": {
        "en": "📖 *Looking into \"{dish}\"*\n_About 5-10 seconds..._",
        "zh": "📖 *正在为你介绍《{dish}》*\n_约需 5-10 秒..._",
        "zh-tw": "📖 *正在為你介紹《{dish}》*\n_約需 5-10 秒..._",
        "ja": "📖 *「{dish}」について調べています*\n_約5-10秒..._",
        "ko": "📖 *\"{dish}\" 정보 찾는 중*\n_약 5-10초..._",
        "es": "📖 *Investigando \"{dish}\"*\n_Unos 5-10 segundos..._",
        "de": "📖 *Recherchiere \"{dish}\"*\n_Etwa 5-10 Sekunden..._",
        "fr": "📖 *Recherche sur \"{dish}\"*\n_Environ 5-10 secondes..._",
        "ru": "📖 *Изучаю \"{dish}\"*\n_Около 5-10 секунд..._",
        "it": "📖 *Indago su \"{dish}\"*\n_Circa 5-10 secondi..._",
        "pt": "📖 *Pesquisando \"{dish}\"*\n_Cerca de 5-10 segundos..._",
        "nl": "📖 *Onderzoek naar \"{dish}\"*\n_Ongeveer 5-10 seconden..._",
        "pl": "📖 *Badam \"{dish}\"*\n_Około 5-10 sekund..._",
        "sv": "📖 *Tittar närmare på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
        "da": "📖 *Ser nærmere på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
        "no": "📖 *Ser nærmere på \"{dish}\"*\n_Cirka 5-10 sekunder..._",
        "fi": "📖 *Tutkin \"{dish}\"*\n_Noin 5-10 sekuntia..._",
        "cs": "📖 *Zjišťuji o \"{dish}\"*\n_Asi 5-10 sekund..._",
        "hu": "📖 *\"{dish}\" után nézek*\n_Kb. 5-10 másodperc..._",
        "el": "📖 *Ψάχνω για το \"{dish}\"*\n_Περίπου 5-10 δευτερόλεπτα..._",
        "tr": "📖 *\"{dish}\" araştırılıyor*\n_Yaklaşık 5-10 saniye..._",
        "uk": "📖 *Досліджую \"{dish}\"*\n_Близько 5-10 секунд..._",
        "ar": "📖 *أبحث عن \"{dish}\"*\n_حوالي 5-10 ثوانٍ..._",
        "he": "📖 *מחפש מידע על \"{dish}\"*\n_כ-5-10 שניות..._",
        "hi": "📖 *\"{dish}\" के बारे में जानकारी देख रहा हूं*\n_लगभग 5-10 सेकंड..._",
        "vi": "📖 *Đang tìm hiểu về \"{dish}\"*\n_Khoảng 5-10 giây..._",
        "th": "📖 *กำลังค้นหาข้อมูล \"{dish}\"*\n_ประมาณ 5-10 วินาที..._",
        "id": "📖 *Mencari informasi \"{dish}\"*\n_Sekitar 5-10 detik..._",
        "ms": "📖 *Mencari maklumat \"{dish}\"*\n_Kira-kira 5-10 saat..._",
        "tl": "📖 *Hinahanap ang impormasyon ng \"{dish}\"*\n_Mga 5-10 segundo..._",
    },

    "tell_invalid": {
        "en": "⚠️ Invalid format. Use `tell 1` to learn about dish #1 from the recent menu.",
        "zh": "⚠️ 格式错误。请发送 `tell 1` 来了解最近菜单中的第 1 道菜。",
        "zh-tw": "⚠️ 格式錯誤。請傳送 `tell 1` 來了解最近菜單中的第 1 道菜。",
        "ja": "⚠️ 形式が違います。`tell 1` で最近のメニューの1番目について教えます。",
        "ko": "⚠️ 형식 오류. 최근 메뉴의 1번 음식을 알아보려면 `tell 1` 을 보내세요.",
        "es": "⚠️ Formato inválido. Usa `tell 1` para conocer el plato #1 del menú reciente.",
        "de": "⚠️ Ungültiges Format. Verwende `tell 1` für Gericht #1 aus dem letzten Menü.",
        "fr": "⚠️ Format invalide. Utilisez `tell 1` pour en savoir plus sur le plat #1 du menu récent.",
        "ru": "⚠️ Неверный формат. Используйте `tell 1` для информации о блюде #1 из недавнего меню.",
        "it": "⚠️ Formato non valido. Usa `tell 1` per conoscere il piatto #1 del menu recente.",
        "pt": "⚠️ Formato inválido. Use `tell 1` para conhecer o prato #1 do menu recente.",
        "nl": "⚠️ Ongeldig formaat. Gebruik `tell 1` om gerecht #1 uit het recente menu te leren kennen.",
        "pl": "⚠️ Nieprawidłowy format. Użyj `tell 1`, aby poznać danie #1 z ostatniego menu.",
        "sv": "⚠️ Ogiltigt format. Använd `tell 1` för att lära dig om rätt #1 från senaste menyn.",
        "da": "⚠️ Ugyldigt format. Brug `tell 1` for at lære om ret #1 fra den seneste menu.",
        "no": "⚠️ Ugyldig format. Bruk `tell 1` for å lære om rett #1 fra siste meny.",
        "fi": "⚠️ Virheellinen muoto. Käytä `tell 1` saadaksesi tietoa annoksesta #1 viimeisestä menusta.",
        "cs": "⚠️ Neplatný formát. Použijte `tell 1` pro informace o pokrmu #1 z nedávného menu.",
        "hu": "⚠️ Érvénytelen formátum. Használd a `tell 1`-et az utolsó menü #1-es ételéről.",
        "el": "⚠️ Μη έγκυρη μορφή. Χρησιμοποιήστε `tell 1` για το πιάτο #1 από το πρόσφατο μενού.",
        "tr": "⚠️ Geçersiz format. Son menüdeki #1 yemeği öğrenmek için `tell 1` kullanın.",
        "uk": "⚠️ Невірний формат. Використовуйте `tell 1`, щоб дізнатись про страву #1 з останнього меню.",
        "ar": "⚠️ تنسيق غير صحيح. استخدم `tell 1` لمعرفة الطبق #1 من القائمة الأخيرة.",
        "he": "⚠️ פורמט לא תקין. השתמש ב-`tell 1` כדי ללמוד על מנה #1 מהתפריט האחרון.",
        "hi": "⚠️ अमान्य प्रारूप। हाल के मेनू के व्यंजन #1 के बारे में जानने के लिए `tell 1` भेजें।",
        "vi": "⚠️ Định dạng không hợp lệ. Dùng `tell 1` để biết về món #1 trong thực đơn gần đây.",
        "th": "⚠️ รูปแบบไม่ถูกต้อง ใช้ `tell 1` เพื่อดูข้อมูลเมนู #1 จากเมนูล่าสุด",
        "id": "⚠️ Format tidak valid. Gunakan `tell 1` untuk mengetahui menu #1 dari menu terbaru.",
        "ms": "⚠️ Format tidak sah. Gunakan `tell 1` untuk mengetahui menu #1 dari menu terkini.",
        "tl": "⚠️ Maling format. Gamitin ang `tell 1` para malaman ang ulam #1 mula sa pinakabagong menu.",
    },

    "tell_no_menu_or_invalid": {
        "en": "⚠️ No recent menu, or number out of range (1-{max_index}). Send a menu photo first.",
        "zh": "⚠️ 没有最近的菜单，或编号超出范围 (1-{max_index})。请先发菜单照片。",
        "zh-tw": "⚠️ 沒有最近的菜單，或編號超出範圍 (1-{max_index})。請先傳菜單照片。",
        "ja": "⚠️ 最近のメニューがない、または番号が範囲外 (1-{max_index})。まずメニューを送ってください。",
        "ko": "⚠️ 최근 메뉴 없음, 또는 번호 범위 초과 (1-{max_index}). 먼저 메뉴 사진을 보내세요.",
        "es": "⚠️ Sin menú reciente, o número fuera de rango (1-{max_index}). Envía una foto del menú primero.",
        "de": "⚠️ Kein aktuelles Menü oder Nummer außerhalb des Bereichs (1-{max_index}). Sende zuerst ein Menüfoto.",
        "fr": "⚠️ Pas de menu récent ou numéro hors de portée (1-{max_index}). Envoyez d'abord une photo du menu.",
        "ru": "⚠️ Нет недавнего меню или номер вне диапазона (1-{max_index}). Сначала отправьте фото меню.",
        "it": "⚠️ Nessun menu recente, o numero fuori range (1-{max_index}). Invia prima una foto del menu.",
        "pt": "⚠️ Sem menu recente, ou número fora do intervalo (1-{max_index}). Envie uma foto do menu primeiro.",
        "nl": "⚠️ Geen recent menu, of nummer buiten bereik (1-{max_index}). Stuur eerst een menufoto.",
        "pl": "⚠️ Brak ostatniego menu, lub numer poza zakresem (1-{max_index}). Najpierw wyślij zdjęcie menu.",
        "sv": "⚠️ Ingen senaste meny, eller nummer utanför intervall (1-{max_index}). Skicka först ett menyfoto.",
        "da": "⚠️ Ingen seneste menu, eller nummer uden for området (1-{max_index}). Send først et menubillede.",
        "no": "⚠️ Ingen siste meny, eller nummer utenfor området (1-{max_index}). Send først et menybilde.",
        "fi": "⚠️ Ei viimeisintä menua, tai numero alueen ulkopuolella (1-{max_index}). Lähetä ensin kuva menusta.",
        "cs": "⚠️ Žádné nedávné menu, nebo číslo mimo rozsah (1-{max_index}). Pošlete nejprve fotku menu.",
        "hu": "⚠️ Nincs friss menü, vagy a szám tartományon kívül (1-{max_index}). Először küldj menüfotót.",
        "el": "⚠️ Δεν υπάρχει πρόσφατο μενού, ή αριθμός εκτός εύρους (1-{max_index}). Στείλτε πρώτα φωτό του μενού.",
        "tr": "⚠️ Yakın zamanda menü yok, veya numara aralık dışı (1-{max_index}). Önce menü fotoğrafı gönderin.",
        "uk": "⚠️ Немає недавнього меню, або номер поза діапазоном (1-{max_index}). Спочатку надішліть фото меню.",
        "ar": "⚠️ لا توجد قائمة حديثة، أو الرقم خارج النطاق (1-{max_index}). أرسل صورة القائمة أولاً.",
        "he": "⚠️ אין תפריט אחרון, או מספר מחוץ לטווח (1-{max_index}). שלח תחילה תמונת תפריט.",
        "hi": "⚠️ कोई हालिया मेनू नहीं, या नंबर सीमा से बाहर (1-{max_index})। पहले मेनू की फोटो भेजें।",
        "vi": "⚠️ Không có thực đơn gần đây, hoặc số ngoài phạm vi (1-{max_index}). Gửi ảnh thực đơn trước.",
        "th": "⚠️ ไม่มีเมนูล่าสุด หรือหมายเลขเกินช่วง (1-{max_index}) กรุณาส่งภาพเมนูก่อน",
        "id": "⚠️ Tidak ada menu terbaru, atau nomor di luar rentang (1-{max_index}). Kirim foto menu dulu.",
        "ms": "⚠️ Tiada menu terkini, atau nombor di luar julat (1-{max_index}). Hantar foto menu dahulu.",
        "tl": "⚠️ Walang kamakailang menu, o numero labas sa saklaw (1-{max_index}). Magpadala muna ng litrato ng menu.",
    },

    "dish_list_legend": {
        "en": "\n_💡 #N = original menu number · Send `order 1,3` for ordering phrases · Send `tell 1` for dish background_",
        "zh": "\n_💡 #N = 菜单原编号 · 发送 `order 1,3` 获取点餐话术 · 发送 `tell 1` 了解菜品背景_",
        "zh-tw": "\n_💡 #N = 菜單原編號 · 傳送 `order 1,3` 取得點餐話術 · 傳送 `tell 1` 了解菜品背景_",
        "ja": "\n_💡 #N = メニュー番号 · `order 1,3` で注文フレーズ · `tell 1` で料理の背景_",
        "ko": "\n_💡 #N = 메뉴 원본 번호 · `order 1,3` 주문 문구 · `tell 1` 음식 배경_",
        "es": "\n_💡 #N = número original del menú · Envía `order 1,3` para frases de pedido · `tell 1` para info del plato_",
        "de": "\n_💡 #N = ursprüngliche Menünummer · `order 1,3` für Bestellsätze · `tell 1` für Gerichtshintergrund_",
        "fr": "\n_💡 #N = numéro original du menu · `order 1,3` pour phrases de commande · `tell 1` pour le contexte du plat_",
        "ru": "\n_💡 #N = оригинальный номер меню · `order 1,3` фразы заказа · `tell 1` контекст блюда_",
        "it": "\n_💡 #N = numero originale del menu · `order 1,3` per frasi di ordinazione · `tell 1` per contesto piatto_",
        "pt": "\n_💡 #N = número original do menu · `order 1,3` para frases de pedido · `tell 1` para contexto do prato_",
        "nl": "\n_💡 #N = origineel menunummer · `order 1,3` voor bestelzinnen · `tell 1` voor gerechtsachtergrond_",
        "pl": "\n_💡 #N = oryginalny numer w menu · `order 1,3` frazy zamówienia · `tell 1` kontekst dania_",
        "sv": "\n_💡 #N = ursprungligt menynummer · `order 1,3` för beställningsfraser · `tell 1` för rättens bakgrund_",
        "da": "\n_💡 #N = oprindeligt menunummer · `order 1,3` for bestillingsfraser · `tell 1` for rettens baggrund_",
        "no": "\n_💡 #N = opprinnelig menynummer · `order 1,3` for bestillingsfraser · `tell 1` for rettens bakgrunn_",
        "fi": "\n_💡 #N = alkuperäinen menunumero · `order 1,3` tilauslauseet · `tell 1` annoksen tausta_",
        "cs": "\n_💡 #N = původní číslo v menu · `order 1,3` fráze pro objednání · `tell 1` kontext pokrmu_",
        "hu": "\n_💡 #N = eredeti menüszám · `order 1,3` rendelési kifejezések · `tell 1` étel háttér_",
        "el": "\n_💡 #N = αρχικός αριθμός μενού · `order 1,3` φράσεις παραγγελίας · `tell 1` ιστορικό πιάτου_",
        "tr": "\n_💡 #N = orijinal menü numarası · `order 1,3` sipariş ifadeleri · `tell 1` yemek bilgisi_",
        "uk": "\n_💡 #N = оригінальний номер меню · `order 1,3` фрази замовлення · `tell 1` контекст страви_",
        "ar": "\n_💡 #N = الرقم الأصلي في القائمة · `order 1,3` لعبارات الطلب · `tell 1` لخلفية الطبق_",
        "he": "\n_💡 #N = מספר תפריט מקורי · `order 1,3` לביטויי הזמנה · `tell 1` לרקע המנה_",
        "hi": "\n_💡 #N = मेनू का मूल नंबर · ऑर्डर वाक्यांश के लिए `order 1,3` · व्यंजन की पृष्ठभूमि के लिए `tell 1`_",
        "vi": "\n_💡 #N = số gốc trên thực đơn · `order 1,3` câu gọi món · `tell 1` thông tin món_",
        "th": "\n_💡 #N = หมายเลขเดิมในเมนู · `order 1,3` วลีสั่งอาหาร · `tell 1` ข้อมูลเมนู_",
        "id": "\n_💡 #N = nomor asli menu · Kirim `order 1,3` untuk frasa pemesanan · `tell 1` untuk info menu_",
        "ms": "\n_💡 #N = nombor asal menu · Hantar `order 1,3` untuk frasa pesanan · `tell 1` untuk info menu_",
        "tl": "\n_💡 #N = orihinal na numero ng menu · `order 1,3` para sa pang-order na pananalita · `tell 1` para sa background ng ulam_",
    },

    "risk_summary_label": {
        "en": "Risk Summary",
        "zh": "风险总览",
        "zh-tw": "風險總覽",
        "ja": "リスク概要",
        "ko": "위험 요약",
        "es": "Resumen de Riesgos",
        "de": "Risikoübersicht",
        "fr": "Résumé des Risques",
        "ru": "Сводка рисков",
        "it": "Riepilogo Rischi",
        "pt": "Resumo de Riscos",
        "nl": "Risico-overzicht",
        "pl": "Podsumowanie Ryzyka",
        "sv": "Risköversikt",
        "da": "Risikooversigt",
        "no": "Risikooversikt",
        "fi": "Riskien yhteenveto",
        "cs": "Přehled rizik",
        "hu": "Kockázati Összefoglaló",
        "el": "Σύνοψη Κινδύνων",
        "tr": "Risk Özeti",
        "uk": "Огляд ризиків",
        "ar": "ملخص المخاطر",
        "he": "סיכום סיכונים",
        "hi": "जोखिम सारांश",
        "vi": "Tóm Tắt Rủi Ro",
        "th": "สรุปความเสี่ยง",
        "id": "Ringkasan Risiko",
        "ms": "Ringkasan Risiko",
        "tl": "Buod ng Panganib",
    },

    "top3_label": {
        "en": "TOP 3 Recommended",
        "zh": "TOP 3 推荐",
        "zh-tw": "TOP 3 推薦",
        "ja": "おすすめ TOP 3",
        "ko": "TOP 3 추천",
        "es": "TOP 3 Recomendados",
        "de": "TOP 3 Empfehlungen",
        "fr": "TOP 3 Recommandés",
        "ru": "ТОП 3 рекомендации",
        "it": "TOP 3 Consigliati",
        "pt": "TOP 3 Recomendados",
        "nl": "TOP 3 Aanbevolen",
        "pl": "TOP 3 Polecane",
        "sv": "TOP 3 Rekommenderade",
        "da": "TOP 3 Anbefalede",
        "no": "TOP 3 Anbefalte",
        "fi": "TOP 3 Suositukset",
        "cs": "TOP 3 Doporučené",
        "hu": "TOP 3 Ajánlott",
        "el": "TOP 3 Προτεινόμενα",
        "tr": "TOP 3 Öneri",
        "uk": "ТОП 3 рекомендації",
        "ar": "أفضل 3 توصيات",
        "he": "TOP 3 מומלצים",
        "hi": "TOP 3 अनुशंसित",
        "vi": "TOP 3 Đề Xuất",
        "th": "TOP 3 แนะนำ",
        "id": "TOP 3 Rekomendasi",
        "ms": "TOP 3 Cadangan",
        "tl": "TOP 3 Inirerekomenda",
    },

    # 全程陪餐：菜品照片识别区块标题
    "dish_report_label": {
        "en": "Dish Identification",
        "zh": "菜品识别",
        "zh-tw": "菜品識別",
        "ja": "料理の識別",
        "ko": "요리 식별",
        "es": "Identificación del Plato",
        "de": "Gerichtidentifikation",
        "fr": "Identification du Plat",
        "ru": "Распознавание блюда",
        "it": "Identificazione del Piatto",
        "pt": "Identificação do Prato",
        "nl": "Gerechtidentificatie",
        "pl": "Identyfikacja Dania",
        "sv": "Rättidentifiering",
        "da": "Retidentifikation",
        "no": "Rettidentifikasjon",
        "fi": "Ruoan tunnistus",
        "cs": "Identifikace pokrmu",
        "hu": "Étel azonosítása",
        "el": "Αναγνώριση Πιάτου",
        "tr": "Yemek Tanımlama",
        "uk": "Розпізнавання страви",
        "ar": "التعرف على الطبق",
        "he": "זיהוי המנה",
        "hi": "व्यंजन पहचान",
        "vi": "Nhận dạng món ăn",
        "th": "การระบุอาหาร",
        "id": "Identifikasi Hidangan",
        "ms": "Pengenalan Hidangan",
        "tl": "Pagkilala sa Putahe",
    },

    # 全程陪餐：账单照片分析区块标题
    "bill_report_label": {
        "en": "Bill Analysis",
        "zh": "账单分析",
        "zh-tw": "帳單分析",
        "ja": "会計の分析",
        "ko": "계산서 분석",
        "es": "Análisis de Cuenta",
        "de": "Rechnungsanalyse",
        "fr": "Analyse de l'Addition",
        "ru": "Анализ счёта",
        "it": "Analisi del Conto",
        "pt": "Análise da Conta",
        "nl": "Rekeninganalyse",
        "pl": "Analiza Rachunku",
        "sv": "Notaanalys",
        "da": "Regningsanalyse",
        "no": "Regningsanalyse",
        "fi": "Laskun analyysi",
        "cs": "Analýza účtu",
        "hu": "Számla elemzése",
        "el": "Ανάλυση Λογαριασμού",
        "tr": "Hesap Analizi",
        "uk": "Аналіз рахунку",
        "ar": "تحليل الفاتورة",
        "he": "ניתוח חשבון",
        "hi": "बिल विश्लेषण",
        "vi": "Phân tích hóa đơn",
        "th": "การวิเคราะห์บิล",
        "id": "Analisis Tagihan",
        "ms": "Analisis Bil",
        "tl": "Pagsusuri ng Bill",
    },

    # 全程陪餐：UNKNOWN 图片类型时给用户的提示
    "unknown_image_hint": {
        "en": "🤔 Hmm, this photo doesn't quite look like a menu, dish, or bill. Could you send a clearer one of those?",
        "zh": "🤔 这张照片看起来不像菜单、菜品或账单，能换一张更清晰的吗？",
        "zh-tw": "🤔 這張照片看起來不像菜單、菜品或帳單，能換一張更清晰的嗎？",
        "ja": "🤔 メニュー、料理、お会計のいずれにも見えません。もう一枚送っていただけますか？",
        "ko": "🤔 이 사진이 메뉴, 요리, 계산서로 보이지 않아요. 더 선명한 사진을 보내주실 수 있나요?",
        "es": "🤔 Esta foto no parece un menú, un plato ni una cuenta. ¿Podrías enviar una más clara?",
        "de": "🤔 Dieses Foto sieht nicht nach Menü, Gericht oder Rechnung aus. Kannst du ein klareres senden?",
        "fr": "🤔 Cette photo ne ressemble pas à un menu, un plat ou une addition. Peux-tu en envoyer une plus claire ?",
        "ru": "🤔 Это фото не похоже на меню, блюдо или счёт. Можешь прислать чёткое?",
        "it": "🤔 Questa foto non sembra un menu, un piatto o un conto. Puoi inviarne una più chiara?",
        "pt": "🤔 Esta foto não parece um cardápio, prato ou conta. Pode enviar uma mais clara?",
        "nl": "🤔 Deze foto lijkt niet op een menu, gerecht of rekening. Kun je een duidelijkere sturen?",
        "pl": "🤔 To zdjęcie nie wygląda na menu, danie ani rachunek. Możesz wysłać wyraźniejsze?",
        "sv": "🤔 Det här fotot ser inte ut som en meny, en rätt eller en nota. Kan du skicka en tydligare?",
        "da": "🤔 Dette billede ligner ikke en menu, en ret eller en regning. Kan du sende et tydeligere?",
        "no": "🤔 Dette bildet ligner ikke på en meny, en rett eller en regning. Kan du sende et tydeligere?",
        "fi": "🤔 Tämä kuva ei näytä ruokalistalta, annokselta tai laskulta. Voitko lähettää selkeämmän?",
        "cs": "🤔 Tato fotka nevypadá jako jídelní lístek, jídlo ani účet. Můžeš poslat zřetelnější?",
        "hu": "🤔 Ez a kép nem tűnik étlapnak, ételnek vagy számlának. Tudnál egy tisztábbat küldeni?",
        "el": "🤔 Αυτή η φωτογραφία δεν μοιάζει με μενού, πιάτο ή λογαριασμό. Μπορείς να στείλεις μια πιο καθαρή;",
        "tr": "🤔 Bu fotoğraf menü, yemek veya hesap gibi görünmüyor. Daha net bir tane gönderebilir misin?",
        "uk": "🤔 Це фото не схоже на меню, страву чи рахунок. Можеш надіслати чіткіше?",
        "ar": "🤔 لا تبدو هذه الصورة قائمة طعام أو طبقًا أو فاتورة. هل يمكنك إرسال صورة أوضح؟",
        "he": "🤔 התמונה הזו לא נראית כמו תפריט, מנה או חשבון. אפשר לשלוח אחת ברורה יותר?",
        "hi": "🤔 यह तस्वीर मेनू, व्यंजन या बिल जैसी नहीं दिख रही। क्या आप एक स्पष्ट तस्वीर भेज सकते हैं?",
        "vi": "🤔 Ảnh này trông không giống thực đơn, món ăn hay hóa đơn. Bạn có thể gửi ảnh rõ hơn không?",
        "th": "🤔 รูปนี้ไม่เหมือนเมนู อาหาร หรือบิล ส่งรูปที่ชัดเจนกว่านี้ได้ไหม?",
        "id": "🤔 Foto ini sepertinya bukan menu, hidangan, atau tagihan. Bisa kirim yang lebih jelas?",
        "ms": "🤔 Foto ini nampaknya bukan menu, hidangan atau bil. Boleh hantar yang lebih jelas?",
        "tl": "🤔 Mukhang hindi ito menu, putahe, o bill. Pwede po bang magpadala ng mas malinaw?",
    },

    # 位置感知：location: 命令的反馈
    "location_set_ok": {
        "en": "📍 *Destination set:* {country}\n_Tipping advice & dish picks will adapt to local custom._",
        "zh": "📍 *目的地已设为：* {country}\n_小费建议和菜品推荐会按当地习惯调整。_",
        "zh-tw": "📍 *目的地已設為：* {country}\n_小費建議和菜品推薦會按當地習慣調整。_",
        "ja": "📍 *目的地を設定：* {country}\n_チップやおすすめ料理が現地慣習に合わせて調整されます。_",
        "ko": "📍 *목적지 설정:* {country}\n_팁 안내와 추천 요리가 현지 관습에 맞춰집니다._",
        "es": "📍 *Destino establecido:* {country}\n_Los consejos de propina y recomendaciones se adaptarán a la costumbre local._",
        "de": "📍 *Reiseziel gesetzt:* {country}\n_Trinkgeld-Tipps und Empfehlungen passen sich an lokale Gepflogenheiten an._",
        "fr": "📍 *Destination définie :* {country}\n_Les conseils sur les pourboires et recommandations s'adapteront aux coutumes locales._",
        "ru": "📍 *Пункт назначения:* {country}\n_Советы по чаевым и рекомендации блюд адаптируются к местным обычаям._",
        "it": "📍 *Destinazione impostata:* {country}\n_I consigli su mance e i suggerimenti si adatteranno alle usanze locali._",
        "pt": "📍 *Destino definido:* {country}\n_Dicas de gorjeta e recomendações se adaptarão aos costumes locais._",
        "nl": "📍 *Bestemming ingesteld:* {country}\n_Fooi-advies en aanbevelingen passen zich aan aan lokale gewoontes._",
        "pl": "📍 *Cel ustawiony:* {country}\n_Porady o napiwkach i rekomendacje dostosują się do lokalnych zwyczajów._",
        "sv": "📍 *Destination satt:* {country}\n_Dricks-råd och rekommendationer anpassas till lokala seder._",
        "da": "📍 *Destination indstillet:* {country}\n_Drikkepenge-råd og anbefalinger tilpasses lokale skikke._",
        "no": "📍 *Reisemål satt:* {country}\n_Tips-råd og anbefalinger tilpasses lokale skikker._",
        "fi": "📍 *Kohde asetettu:* {country}\n_Tippi-neuvot ja suositukset mukautuvat paikallisiin tapoihin._",
        "cs": "📍 *Cíl nastaven:* {country}\n_Rady ohledně spropitného a doporučení se přizpůsobí místním zvyklostem._",
        "hu": "📍 *Úti cél beállítva:* {country}\n_A borravaló-tanácsok és ajánlások a helyi szokásokhoz igazodnak._",
        "el": "📍 *Προορισμός:* {country}\n_Οι συμβουλές για το φιλοδώρημα και οι προτάσεις θα προσαρμοστούν στις τοπικές συνήθειες._",
        "tr": "📍 *Hedef belirlendi:* {country}\n_Bahşiş önerileri ve yemek tavsiyeleri yerel adetlere uyarlanacak._",
        "uk": "📍 *Пункт призначення:* {country}\n_Поради щодо чайових і рекомендації страв адаптуються до місцевих звичаїв._",
        "ar": "📍 *تم تعيين الوجهة:* {country}\n_ستتكيف نصائح البقشيش وتوصيات الأطباق مع العادات المحلية._",
        "he": "📍 *יעד נקבע:* {country}\n_עצות לטיפ והמלצות מנות יותאמו למנהג המקומי._",
        "hi": "📍 *गंतव्य सेट किया गया:* {country}\n_टिप सलाह और व्यंजन सिफारिशें स्थानीय रिवाज के अनुसार बदलेंगी।_",
        "vi": "📍 *Đã đặt điểm đến:* {country}\n_Gợi ý tiền tip và món ăn sẽ điều chỉnh theo phong tục địa phương._",
        "th": "📍 *ตั้งจุดหมายปลายทาง:* {country}\n_คำแนะนำเรื่องทิปและเมนูจะปรับตามธรรมเนียมท้องถิ่น_",
        "id": "📍 *Tujuan diatur:* {country}\n_Saran tip dan rekomendasi menu akan menyesuaikan adat lokal._",
        "ms": "📍 *Destinasi ditetapkan:* {country}\n_Saranan tip dan cadangan menu akan disesuaikan dengan adat tempatan._",
        "tl": "📍 *Destinasyon nakatakda:* {country}\n_Mga payo sa tip at rekomendasyon ay aakma sa lokal na kaugalian._",
    },

    "location_cleared": {
        "en": "📍 Destination cleared. I'll infer location from the bill image or your phone number.",
        "zh": "📍 目的地已清除。我会从账单图片或你的手机号推断位置。",
        "zh-tw": "📍 目的地已清除。我會從帳單圖片或你的手機號推斷位置。",
        "ja": "📍 目的地をクリアしました。お会計の画像や電話番号から推測します。",
        "ko": "📍 목적지가 삭제되었습니다. 계산서 이미지나 전화번호로 추측합니다.",
        "es": "📍 Destino borrado. Inferiré la ubicación de la imagen de la cuenta o tu número.",
        "de": "📍 Reiseziel gelöscht. Ich leite den Ort aus dem Rechnungsbild oder deiner Nummer ab.",
        "fr": "📍 Destination effacée. Je déduirai la localisation depuis l'image de l'addition ou ton numéro.",
        "ru": "📍 Пункт назначения сброшен. Определю местоположение по изображению счёта или номеру.",
        "it": "📍 Destinazione cancellata. Dedurrò la posizione dall'immagine del conto o dal tuo numero.",
        "pt": "📍 Destino limpo. Inferirei a localização pela imagem da conta ou seu número.",
        "nl": "📍 Bestemming gewist. Ik leid de locatie af van de rekening of je nummer.",
        "pl": "📍 Cel wyczyszczony. Wywnioskuję lokalizację z obrazu rachunku lub numeru.",
        "sv": "📍 Destination rensad. Jag härleder platsen från notabilden eller ditt nummer.",
        "da": "📍 Destination ryddet. Jeg udleder placering fra regningsbilledet eller dit nummer.",
        "no": "📍 Reisemål fjernet. Jeg utleder sted fra regningsbildet eller nummeret ditt.",
        "fi": "📍 Kohde poistettu. Päättelen sijainnin laskukuvasta tai numerostasi.",
        "cs": "📍 Cíl smazán. Místo odvodím z obrázku účtu nebo vašeho čísla.",
        "hu": "📍 Úti cél törölve. A helyet a számla képéből vagy számodból következtetem ki.",
        "el": "📍 Ο προορισμός διαγράφηκε. Θα συμπεράνω την τοποθεσία από την εικόνα του λογαριασμού ή τον αριθμό σας.",
        "tr": "📍 Hedef temizlendi. Konumu hesap fotoğrafından veya numaranızdan çıkaracağım.",
        "uk": "📍 Пункт призначення видалено. Визначу місцезнаходження за зображенням рахунку або номером.",
        "ar": "📍 تم مسح الوجهة. سأستنتج الموقع من صورة الفاتورة أو رقمك.",
        "he": "📍 היעד נמחק. אסיק את המיקום מתמונת החשבון או ממספרך.",
        "hi": "📍 गंतव्य साफ़ कर दिया गया। मैं बिल की तस्वीर या आपके नंबर से स्थान का अनुमान लगाऊंगा।",
        "vi": "📍 Đã xoá điểm đến. Tôi sẽ suy ra vị trí từ ảnh hoá đơn hoặc số của bạn.",
        "th": "📍 ลบจุดหมายปลายทางแล้ว ฉันจะอนุมานสถานที่จากรูปบิลหรือเบอร์โทรของคุณ",
        "id": "📍 Tujuan dihapus. Saya akan menyimpulkan lokasi dari gambar tagihan atau nomor Anda.",
        "ms": "📍 Destinasi dipadam. Saya akan menyimpulkan lokasi daripada gambar bil atau nombor anda.",
        "tl": "📍 Nabura ang destinasyon. Hihinuhain ko ang lokasyon mula sa litrato ng bill o numero mo.",
    },

    "location_too_long": {
        "en": "❌ Location name too long (max {max_len} chars). Try a country or city name.",
        "zh": "❌ 目的地名称过长（最长 {max_len} 字符）。请输入国家或城市名。",
        "zh-tw": "❌ 目的地名稱過長（最長 {max_len} 字元）。請輸入國家或城市名。",
        "ja": "❌ 目的地名が長すぎます（最大 {max_len} 文字）。国名や都市名を入力してください。",
        "ko": "❌ 목적지 이름이 너무 깁니다 (최대 {max_len}자). 국가 또는 도시명을 입력하세요.",
        "es": "❌ Nombre de destino demasiado largo (máx. {max_len} caracteres). Prueba un país o ciudad.",
        "de": "❌ Reiseziel zu lang (max. {max_len} Zeichen). Versuche einen Land- oder Stadtnamen.",
        "fr": "❌ Nom de destination trop long (max {max_len} caractères). Essaie un pays ou une ville.",
        "ru": "❌ Слишком длинное название (макс. {max_len} символов). Введите страну или город.",
        "it": "❌ Nome destinazione troppo lungo (max {max_len} caratteri). Prova con paese o città.",
        "pt": "❌ Nome do destino muito longo (máx {max_len} caracteres). Tente país ou cidade.",
        "nl": "❌ Bestemmingsnaam te lang (max {max_len} tekens). Probeer een land of stad.",
        "pl": "❌ Nazwa celu zbyt długa (maks. {max_len} znaków). Spróbuj kraj lub miasto.",
        "sv": "❌ Destinationsnamn för långt (max {max_len} tecken). Försök med land eller stad.",
        "da": "❌ Destination for lang (maks {max_len} tegn). Prøv land eller by.",
        "no": "❌ Reisemål for langt (maks {max_len} tegn). Prøv land eller by.",
        "fi": "❌ Kohteen nimi liian pitkä (enint. {max_len} merkkiä). Kokeile maata tai kaupunkia.",
        "cs": "❌ Název cíle příliš dlouhý (max. {max_len} znaků). Zkuste zemi nebo město.",
        "hu": "❌ Az úti cél neve túl hosszú (max. {max_len} karakter). Próbálj országot vagy várost.",
        "el": "❌ Όνομα προορισμού πολύ μεγάλο (μέγιστο {max_len} χαρακτήρες). Δοκίμασε χώρα ή πόλη.",
        "tr": "❌ Hedef adı çok uzun (en fazla {max_len} karakter). Ülke veya şehir adı deneyin.",
        "uk": "❌ Назва пункту призначення занадто довга (макс. {max_len} символів). Спробуйте країну або місто.",
        "ar": "❌ اسم الوجهة طويل جدًا (الحد الأقصى {max_len} حرفًا). جرّب اسم بلد أو مدينة.",
        "he": "❌ שם היעד ארוך מדי (מקסימום {max_len} תווים). נסה מדינה או עיר.",
        "hi": "❌ गंतव्य नाम बहुत लंबा है (अधिकतम {max_len} अक्षर)। देश या शहर का नाम आज़माएं।",
        "vi": "❌ Tên điểm đến quá dài (tối đa {max_len} ký tự). Thử tên quốc gia hoặc thành phố.",
        "th": "❌ ชื่อจุดหมายปลายทางยาวเกินไป (สูงสุด {max_len} ตัวอักษร) ลองใช้ชื่อประเทศหรือเมือง",
        "id": "❌ Nama tujuan terlalu panjang (maks {max_len} karakter). Coba nama negara atau kota.",
        "ms": "❌ Nama destinasi terlalu panjang (maks {max_len} aksara). Cuba nama negara atau bandar.",
        "tl": "❌ Masyadong mahaba ang pangalan ng destinasyon (max {max_len} chars). Subukan ang bansa o lungsod.",
    },

    # 偏好系统：dislike 命令反馈
    "dislike_set_ok": {
        "en": "👎 *Disliked ingredients saved:* {ingredients}\n_Future recommendations will avoid putting these in TOP picks._",
        "zh": "👎 *已记录不喜欢的食材：* {ingredients}\n_今后推荐时这些食材的菜不会进 TOP 推荐。_",
        "zh-tw": "👎 *已記錄不喜歡的食材：* {ingredients}\n_今後推薦時這些食材的菜不會進 TOP 推薦。_",
        "ja": "👎 *苦手な食材を保存：* {ingredients}\n_今後のおすすめでこれらを含む料理は TOP に入りません。_",
        "ko": "👎 *싫어하는 재료 저장:* {ingredients}\n_앞으로 추천에서 이 재료가 든 요리는 TOP에 들지 않습니다._",
        "es": "👎 *Ingredientes que no te gustan:* {ingredients}\n_Las recomendaciones futuras los evitarán en los TOP picks._",
        "de": "👎 *Ungeliebte Zutaten gespeichert:* {ingredients}\n_Zukünftige Empfehlungen meiden sie in den TOP Picks._",
        "fr": "👎 *Ingrédients à éviter enregistrés :* {ingredients}\n_Les futures recommandations les éviteront dans les TOP picks._",
        "ru": "👎 *Нелюбимые ингредиенты сохранены:* {ingredients}\n_Будущие рекомендации будут избегать их в ТОП-подборках._",
        "it": "👎 *Ingredienti sgraditi salvati:* {ingredients}\n_Le future raccomandazioni li eviteranno nei TOP picks._",
        "pt": "👎 *Ingredientes desagradáveis salvos:* {ingredients}\n_Futuras recomendações os evitarão nos TOP picks._",
        "nl": "👎 *Onsmakelijke ingrediënten opgeslagen:* {ingredients}\n_Toekomstige aanbevelingen vermijden ze in de TOP picks._",
        "pl": "👎 *Niesmaczne składniki zapisane:* {ingredients}\n_Przyszłe rekomendacje będą ich unikać w TOP wyborach._",
        "sv": "👎 *Ogillade ingredienser sparade:* {ingredients}\n_Framtida rekommendationer undviker dem i TOP-val._",
        "da": "👎 *Ikke-foretrukne ingredienser gemt:* {ingredients}\n_Fremtidige anbefalinger undgår dem i TOP valg._",
        "no": "👎 *Mislikte ingredienser lagret:* {ingredients}\n_Fremtidige anbefalinger unngår dem i TOP-valg._",
        "fi": "👎 *Inhotut ainekset tallennettu:* {ingredients}\n_Tulevat suositukset välttävät niitä TOP-valinnoissa._",
        "cs": "👎 *Neoblíbené ingredience uloženy:* {ingredients}\n_Budoucí doporučení se jim vyhnou v TOP volbách._",
        "hu": "👎 *Nem szeretett összetevők mentve:* {ingredients}\n_A jövőbeli ajánlások kerülik őket a TOP választásokban._",
        "el": "👎 *Αποθηκεύτηκαν ανεπιθύμητα συστατικά:* {ingredients}\n_Οι μελλοντικές προτάσεις θα τα αποφεύγουν στις TOP επιλογές._",
        "tr": "👎 *Sevilmeyen malzemeler kaydedildi:* {ingredients}\n_Gelecekteki öneriler bunları TOP seçimlerden uzak tutacak._",
        "uk": "👎 *Нелюбі інгредієнти збережено:* {ingredients}\n_Майбутні рекомендації уникатимуть їх у ТОП виборах._",
        "ar": "👎 *تم حفظ المكونات غير المفضلة:* {ingredients}\n_التوصيات المستقبلية ستتجنبها في أفضل الاختيارات._",
        "he": "👎 *רכיבים לא אהובים נשמרו:* {ingredients}\n_המלצות עתידיות יימנעו מהם בבחירות TOP._",
        "hi": "👎 *नापसंद सामग्री सहेजी गई:* {ingredients}\n_भविष्य की सिफारिशें इन्हें TOP picks से बाहर रखेंगी।_",
        "vi": "👎 *Đã lưu nguyên liệu không thích:* {ingredients}\n_Đề xuất sau này sẽ tránh chúng trong TOP picks._",
        "th": "👎 *บันทึกวัตถุดิบที่ไม่ชอบ:* {ingredients}\n_คำแนะนำในอนาคตจะหลีกเลี่ยงสิ่งเหล่านี้ใน TOP picks_",
        "id": "👎 *Bahan tidak disukai disimpan:* {ingredients}\n_Rekomendasi mendatang akan menghindari ini di TOP picks._",
        "ms": "👎 *Bahan tidak digemari disimpan:* {ingredients}\n_Cadangan akan datang akan mengelakkan ini dalam TOP picks._",
        "tl": "👎 *Naitala ang hindi gustong sangkap:* {ingredients}\n_Iiwasan ng mga rekomendasyon ang mga ito sa TOP picks._",
    },

    "dislike_cleared": {
        "en": "👎 Disliked ingredients cleared.",
        "zh": "👎 不喜欢的食材已清除。",
        "zh-tw": "👎 不喜歡的食材已清除。",
        "ja": "👎 苦手な食材をクリアしました。",
        "ko": "👎 싫어하는 재료가 삭제되었습니다.",
        "es": "👎 Ingredientes que no te gustan eliminados.",
        "de": "👎 Ungeliebte Zutaten gelöscht.",
        "fr": "👎 Ingrédients à éviter effacés.",
        "ru": "👎 Нелюбимые ингредиенты сброшены.",
        "it": "👎 Ingredienti sgraditi cancellati.",
        "pt": "👎 Ingredientes desagradáveis limpos.",
        "nl": "👎 Onsmakelijke ingrediënten gewist.",
        "pl": "👎 Niesmaczne składniki wyczyszczone.",
        "sv": "👎 Ogillade ingredienser rensade.",
        "da": "👎 Ikke-foretrukne ingredienser ryddet.",
        "no": "👎 Mislikte ingredienser fjernet.",
        "fi": "👎 Inhotut ainekset poistettu.",
        "cs": "👎 Neoblíbené ingredience smazány.",
        "hu": "👎 Nem szeretett összetevők törölve.",
        "el": "👎 Τα ανεπιθύμητα συστατικά διαγράφηκαν.",
        "tr": "👎 Sevilmeyen malzemeler temizlendi.",
        "uk": "👎 Нелюбі інгредієнти видалено.",
        "ar": "👎 تم مسح المكونات غير المفضلة.",
        "he": "👎 רכיבים לא אהובים נמחקו.",
        "hi": "👎 नापसंद सामग्री साफ़ कर दी गई।",
        "vi": "👎 Đã xoá nguyên liệu không thích.",
        "th": "👎 ลบวัตถุดิบที่ไม่ชอบแล้ว",
        "id": "👎 Bahan tidak disukai dihapus.",
        "ms": "👎 Bahan tidak digemari dipadam.",
        "tl": "👎 Nabura ang hindi gustong sangkap.",
    },

    "like_set_ok": {
        "en": "👍 *Favorite flavors saved:* {flavors}\n_Future TOP picks will lean toward these._",
        "zh": "👍 *已记录喜爱的口味：* {flavors}\n_今后 TOP 推荐会向这些倾斜。_",
        "zh-tw": "👍 *已記錄喜愛的口味：* {flavors}\n_今後 TOP 推薦會向這些傾斜。_",
        "ja": "👍 *好みの味を保存：* {flavors}\n_今後の TOP おすすめはこれらに寄ります。_",
        "ko": "👍 *좋아하는 맛 저장:* {flavors}\n_앞으로 TOP 추천이 이쪽으로 기울어집니다._",
        "es": "👍 *Sabores favoritos guardados:* {flavors}\n_Las TOP picks futuras se inclinarán hacia estos._",
        "de": "👍 *Lieblingsgeschmäcker gespeichert:* {flavors}\n_Zukünftige TOP Picks neigen zu diesen._",
        "fr": "👍 *Saveurs préférées enregistrées :* {flavors}\n_Les futurs TOP picks pencheront vers elles._",
        "ru": "👍 *Любимые вкусы сохранены:* {flavors}\n_Будущие ТОП-подборки будут склоняться к ним._",
        "it": "👍 *Sapori preferiti salvati:* {flavors}\n_I futuri TOP picks tenderanno verso questi._",
        "pt": "👍 *Sabores favoritos salvos:* {flavors}\n_Futuros TOP picks tenderão para estes._",
        "nl": "👍 *Lievelingssmaken opgeslagen:* {flavors}\n_Toekomstige TOP picks neigen naar deze._",
        "pl": "👍 *Ulubione smaki zapisane:* {flavors}\n_Przyszłe TOP picks będą się ku nim skłaniać._",
        "sv": "👍 *Favoritsmaker sparade:* {flavors}\n_Framtida TOP-val lutar mot dessa._",
        "da": "👍 *Yndlingssmage gemt:* {flavors}\n_Fremtidige TOP valg vil lægge sig op ad disse._",
        "no": "👍 *Favorittsmaker lagret:* {flavors}\n_Fremtidige TOP-valg vil heller mot disse._",
        "fi": "👍 *Lempimaut tallennettu:* {flavors}\n_Tulevat TOP-valinnat kallistuvat näihin._",
        "cs": "👍 *Oblíbené chutě uloženy:* {flavors}\n_Budoucí TOP volby se k nim přikloní._",
        "hu": "👍 *Kedvenc ízek mentve:* {flavors}\n_A jövőbeli TOP választások ezekhez fognak hajlani._",
        "el": "👍 *Αποθηκεύτηκαν αγαπημένες γεύσεις:* {flavors}\n_Οι μελλοντικές TOP επιλογές θα κλίνουν προς αυτές._",
        "tr": "👍 *Favori tatlar kaydedildi:* {flavors}\n_Gelecekteki TOP seçimler bunlara yönelecek._",
        "uk": "👍 *Улюблені смаки збережено:* {flavors}\n_Майбутні ТОП вибори схилятимуться до них._",
        "ar": "👍 *تم حفظ النكهات المفضلة:* {flavors}\n_أفضل الاختيارات المستقبلية ستميل إليها._",
        "he": "👍 *טעמים אהובים נשמרו:* {flavors}\n_TOP picks עתידיים יטו לכיוונם._",
        "hi": "👍 *पसंदीदा स्वाद सहेजे गए:* {flavors}\n_भविष्य की TOP picks इन्हीं की ओर झुकेंगी।_",
        "vi": "👍 *Đã lưu hương vị yêu thích:* {flavors}\n_Các TOP picks sau này sẽ thiên về chúng._",
        "th": "👍 *บันทึกรสชาติที่ชอบ:* {flavors}\n_TOP picks ในอนาคตจะเอนไปทางนี้_",
        "id": "👍 *Cita rasa favorit disimpan:* {flavors}\n_TOP picks mendatang akan condong ke ini._",
        "ms": "👍 *Citarasa kegemaran disimpan:* {flavors}\n_TOP picks akan datang akan condong ke arah ini._",
        "tl": "👍 *Naitala ang paboritong lasa:* {flavors}\n_Hahapit dito ang mga TOP picks sa hinaharap._",
    },

    "like_cleared": {
        "en": "👍 Favorite flavors cleared.",
        "zh": "👍 喜爱的口味已清除。",
        "zh-tw": "👍 喜愛的口味已清除。",
        "ja": "👍 好みの味をクリアしました。",
        "ko": "👍 좋아하는 맛이 삭제되었습니다.",
        "es": "👍 Sabores favoritos eliminados.",
        "de": "👍 Lieblingsgeschmäcker gelöscht.",
        "fr": "👍 Saveurs préférées effacées.",
        "ru": "👍 Любимые вкусы сброшены.",
        "it": "👍 Sapori preferiti cancellati.",
        "pt": "👍 Sabores favoritos limpos.",
        "nl": "👍 Lievelingssmaken gewist.",
        "pl": "👍 Ulubione smaki wyczyszczone.",
        "sv": "👍 Favoritsmaker rensade.",
        "da": "👍 Yndlingssmage ryddet.",
        "no": "👍 Favorittsmaker fjernet.",
        "fi": "👍 Lempimaut poistettu.",
        "cs": "👍 Oblíbené chutě smazány.",
        "hu": "👍 Kedvenc ízek törölve.",
        "el": "👍 Οι αγαπημένες γεύσεις διαγράφηκαν.",
        "tr": "👍 Favori tatlar temizlendi.",
        "uk": "👍 Улюблені смаки видалено.",
        "ar": "👍 تم مسح النكهات المفضلة.",
        "he": "👍 טעמים אהובים נמחקו.",
        "hi": "👍 पसंदीदा स्वाद साफ़ कर दिए गए।",
        "vi": "👍 Đã xoá hương vị yêu thích.",
        "th": "👍 ลบรสชาติที่ชอบแล้ว",
        "id": "👍 Cita rasa favorit dihapus.",
        "ms": "👍 Citarasa kegemaran dipadam.",
        "tl": "👍 Nabura ang paboritong lasa.",
    },

    "answering_question": {
        "en": "💭 _Thinking about your menu..._",
        "zh": "💭 _正在结合菜单思考..._",
        "zh-tw": "💭 _正在結合菜單思考..._",
        "ja": "💭 _メニューをもとに考え中..._",
        "ko": "💭 _메뉴를 토대로 생각 중..._",
        "es": "💭 _Pensando sobre tu menú..._",
        "de": "💭 _Denke über dein Menü nach..._",
        "fr": "💭 _Réflexion sur ton menu..._",
        "ru": "💭 _Думаю над твоим меню..._",
        "it": "💭 _Sto pensando al tuo menu..._",
        "pt": "💭 _Pensando no seu menu..._",
        "nl": "💭 _Denkend over je menu..._",
        "pl": "💭 _Myślę nad twoim menu..._",
        "sv": "💭 _Funderar på din meny..._",
        "da": "💭 _Tænker over din menu..._",
        "no": "💭 _Tenker over menyen din..._",
        "fi": "💭 _Mietin menuasi..._",
        "cs": "💭 _Přemýšlím nad tvým menu..._",
        "hu": "💭 _Az étlapodra gondolok..._",
        "el": "💭 _Σκέφτομαι το μενού σου..._",
        "tr": "💭 _Menünü düşünüyorum..._",
        "uk": "💭 _Думаю над твоїм меню..._",
        "ar": "💭 _أفكر في قائمتك..._",
        "he": "💭 _חושב על התפריט שלך..._",
        "hi": "💭 _आपके मेनू पर सोच रहा हूं..._",
        "vi": "💭 _Đang suy nghĩ về thực đơn..._",
        "th": "💭 _กำลังคิดเรื่องเมนู..._",
        "id": "💭 _Memikirkan menu Anda..._",
        "ms": "💭 _Memikirkan menu anda..._",
        "tl": "💭 _Iniisip ang menu mo..._",
    },
}

_FALLBACK_LANG = "en"


def t(key: str, lang: str = "en", **kwargs) -> str:
    """按语言获取模板文本并填充变量。找不到语言则 fallback 到英文。"""
    templates = _TEMPLATES.get(key)
    if templates is None:
        return f"[missing template: {key}]"
    text = templates.get(lang) or templates.get(_FALLBACK_LANG, "")
    if kwargs:
        text = text.format_map(kwargs)
    return text


def is_supported_language(code: str) -> bool:
    return code.lower() in settings.supported_languages
