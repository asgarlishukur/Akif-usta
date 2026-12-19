# Telegram və Cloudflare qoşulması (iPad ilə, addım-addım)

Hamısı iPad-də Safari və Telegram tətbiqi ilə edilir. Terminal və kod lazım deyil. Təxmini vaxt: 20-30 dəqiqə.

**Əsas qayda:** token və açarları **heç vaxt** Claude-a (söhbətə), Telegram-a, e-poçta və ya repo fayllarına yazmayın.
Onlar yalnız GitHub-un gizli "Secrets" bölməsinə daxil edilir. Oradan heç kim (siz də) oxuya bilmir, yalnız avtomatik iş istifadə edir.

Xərc: bu addımların hamısı pulsuzdur. Cloudflare Workers və D1-in pulsuz planı kifayətdir.
R2 (video saxlama) hələ lazım deyil. Aktivləşdirəndə Cloudflare kart istəyə bilər (10 GB-a qədər pulsuz). Bu sizin ayrıca qərarınızdır.

---

## 1. Telegram botu (5 dəq)

1. Telegram-da **@BotFather** axtarın (mavi tik olan rəsmi hesab) → **Start**.
2. `/newbot` yazın.
3. Ad: `Akif Usta`.
4. Username: `akif_usta_bot` (tutulubsa `akif_usta_studio_bot`, `akifusta_az_bot`; sonu `bot` ilə bitməlidir).
5. BotFather uzun bir token göndərir (`123456789:AA...` kimi). Üstünə basıb saxlayın → **Copy**. Hələ heç yerə yapışdırmayın, 3-cü addımda lazım olacaq.
6. BotFather-in mesajındakı `t.me/...` linkinə basın → öz botunuzda **Start** basın (bot `/start` göndərir).
   Vacib: botda `/start`-ı **yalnız siz** basmalısınız. Sistem sizi bot sahibi kimi belə tanıyır.
   Telegram bu mesajı 24 saat saxlayır: deploy-dan bir gün çox əvvəl basmısınızsa, deploy günü botda yenidən `/start` yazın.

## 2. Cloudflare (10-15 dəq)

1. Safari: **dash.cloudflare.com** → hesab yoxdursa **Sign up** (e-poçt + şifrə, pulsuz). E-poçtu təsdiqləyin.
2. Sol menyu → **Workers & Pages**. İlk dəfə girəndə `workers.dev` alt-domen adı istəyə bilər. Hər hansı ad yazın (məs. `akif-usta`) və təsdiqləyin.
3. **Account ID:** Workers & Pages səhifəsinin sağında (iPad-də aşağıda) "Account ID" var → **Copy**. Bunu 3-cü addımda istifadə edəcəksiniz.
4. **API token:** sağ yuxarıda profil ikonu → **My Profile** → **API Tokens** → **Create Token**.
   - "**Edit Cloudflare Workers**" şablonunda **Use template** basın.
   - **Permissions** siyahısına bir sətir əlavə edin: **+ Add more** → `Account` → `D1` → `Edit`.
   - **Account Resources:** `Include` → öz hesabınız. **Zone Resources:** `All zones` qala bilər.
   - **Continue to summary** → **Create Token** → token göstərilir (yalnız **bir dəfə**) → **Copy**.

## 3. GitHub Secrets (5 dəq)

1. Safari: **github.com/asgarlishukur/Akif-usta** → **Settings** (görünmürsə: ekranın aşağısında "Desktop" və ya Safari-də `aA` → **Request Desktop Website**).
2. Sol menyu → **Secrets and variables** → **Actions** → **New repository secret**. Üç secret əlavə edin:

| Name (dəqiq belə) | Secret |
|---|---|
| `TELEGRAM_BOT_TOKEN` | BotFather-in tokeni |
| `CLOUDFLARE_API_TOKEN` | Cloudflare API token |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare Account ID |

Hər birindən sonra **Add secret**. Səhv yazsanız, eyni adla yenidən yaradın (köhnəsini əvəz edir).

## 4. Yoxlama (2 dəq, pulsuz, heç nə deploy etmir)

1. Repo → **Actions** → solda **check-setup** → **Run workflow** → yaşıl **Run workflow**.
2. 1 dəqiqə sonra işə basın. Gözlənilən nəticə:
   - `CLOUDFLARE_API_TOKEN: OK`, `CLOUDFLARE_ACCOUNT_ID: OK`, `TELEGRAM_BOT_TOKEN: OK`
   - `Cloudflare token: OK`, `Telegram token: OK`
   - `Private /start chats waiting: 1`
3. Claude-a yalnız bunu yazın: "check-setup yaşıldır". Token yazmayın.

## 5. Deploy (yalnız siz icazə verəndə)

Deploy hələ **manualdır** və sizin qərarınızdır. Siz "deploy et" deyəndə:
Actions → **deploy-worker** → **Run workflow**. Bu iş özü:
D1 database-i yaradır, Worker-i yerləşdirir, daxili açarları yaradır, Telegram webhook-u qoşur və botda `/start` basan şəxsi (sizi) sahib kimi yadda saxlayır.
Sonra bot yalnız sizə cavab verir. Loglarda token, link, chat id görünmür.

## Problem olarsa

| Görünən | Səbəb | Nə etməli |
|---|---|---|
| `TELEGRAM_BOT_TOKEN: MISSING` | Secret adı səhvdir | Adı dəqiq cədvəldəki kimi yazın |
| `Telegram token: REJECTED` | Token natamam kopyalanıb | BotFather → `/mybots` → bot → **API Token** → yenidən kopyalayın |
| `Cloudflare token: REJECTED` | Token səhv/silinib | 2.4-ü təkrarlayın |
| `Private /start chats waiting: 0` | Botda Start basılmayıb və ya 24 saatdan köhnədir | Botda yenidən `/start` yazın |
| `... waiting: 2` | Başqası da botu açıb | BotFather → `/mybots` → bot → **Revoke token**, yeni tokeni secret-ə yazın, yalnız siz Start basın |
| Token təsadüfən söhbətə yazıldı | Token açıqdır | BotFather-də **Revoke** edin və ya Cloudflare-də tokeni silib yenisini yaradın |
