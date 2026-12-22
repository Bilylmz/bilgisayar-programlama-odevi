# Öğrenci Yazdırma Portalı

Bilgisayar Programlama dersi öğrenci projesi. Gerçek yazıcı, üniversite kimlik sistemi veya kurumsal öğrenci veritabanı ile entegrasyon içermez. Kayıt için deneme verisi kullanılması önerilir.

**Canlı demo:** [portal.ilaisec.com](https://portal.ilaisec.com/)

**Konsol ödevi:** [odev.py](odev.py).

## Mimari

- Python / Flask, Cloudflare Python Workers WSGI
- Cloudflare D1 (SQLite tabanlı kalıcı veri)
- HTML, CSS ve JavaScript arayüzü
- Resend API üzerinden kayıtlı alıcıya parola sıfırlama e-postası
- Domain: `portal.ilaisec.com`

`odev.py` orijinal konsol ödevi olarak ayrı tutulur; web uygulaması onu import etmez. `src/kurallar.py` hesaplama ve doğrulama mantığını taşır.

## Geliştirme ve dağıtım

Python 3.12+, uv, Node.js ve npm ile:

```sh
uv sync
npm ci
npx wrangler login
npx wrangler d1 migrations apply DB --local
uv run pywrangler dev
```

Public repository'de canlı D1 veritabanı kimliği paylaşılmaz. Kendi D1 veritabanınızın kimliğini `wrangler.jsonc` içindeki örnek UUID yerine girin; kendi alan adınızı ve gönderen adresinizi ayarlayın.

```sh
npx wrangler d1 migrations apply DB --remote
uv run pywrangler deploy
```

İlk kurulumda güvenli rastgele bir parola pepper değeri oluşturup `npx wrangler secret put PW_PEPPER` ile ekleyin. Değer veritabanından ayrı tutulur; mevcut hesaplar oluşturulduktan sonra bu secret'ı değiştirmek eski parolaların doğrulanamamasına neden olur.

## Parola sıfırlama

Resend'de `ilaisec.com` gönderen alan adını doğrulayın, yalnızca mail gönderme yetkili API anahtarı oluşturun ve anahtarı Worker secret olarak girin:

```sh
npx wrangler secret put RESEND_API_KEY
```

Anahtar kaynak kodda veya açık yapılandırmada tutulmaz. Sıfırlama bağlantısı her öğrencinin kayıt sırasında verdiği adrese gönderilir; `portal@ilaisec.com` gönderen adrestir. Canlı portalın gönderen alan adı Resend'de doğrulandı. Cloudflare Email Routing yalnızca gelen postaları yönlendirmek üzere ayrı ayarlanabilir. Yeni dağıtımlarda yapılandırma tamamlanana kadar parola sıfırlama endpoint'i hizmetin etkin olmadığını bildirir.

Bağlantı 20 dakika geçerlidir; sunucuda yalnızca SHA-256 özeti tutulur. Kullanıcı yeni parolayı iki kez girer, geçersiz ve süresi dolmuş bağlantılar reddedilir. Parola güncellemesi önceki oturumları geçersiz kılar, aynı bağlantı tekrar kullanılamaz. IP ve alıcı bazlı istek sınırları, CSRF kontrolü, güvenli oturum çerezleri ve hazırlanan SQL sorguları uygulanır. Bu açık erişimli ders demosu gerçek öğrenci kimliğini doğrulamaz; hassas bilgiler veya başka sitelerde kullanılan parolalar girilmemelidir.

## Test

```sh
python -m unittest -v test_schema
```

Kota trigger'ı yazdırma kaydı ve düşümünü aynı D1 SQL işlemiyle yapar. Parolalar Web Crypto PBKDF2-SHA256 (Cloudflare'ın 100.000 iterasyon sınırı), rastgele salt ve ayrı sunucu secret'ı kullanılarak hashlenir; oturum ve sıfırlama token'ları veritabanında hash olarak tutulur. Bu bir ders demosudur; gerçek kurumsal kullanıcılar için ayrı kimlik doğrulama ve kapsamlı güvenlik değerlendirmesi gerekir.
