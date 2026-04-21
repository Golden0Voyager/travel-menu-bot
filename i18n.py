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
