# İlerleme ve yapılacaklar (grup notu)

Son güncelleme: 2026-12-14. Bu belge grubun kendisi için: ne yaptık, kod nerede, sunumu
nasıl bölüşürüz, teslimden önce ne kaldı. Teknik ayrıntılar İngilizce olarak
[README](../README.md)'de.

Canlı adres: https://ceng413-220212020.okan-uni.atptech.services

## Kısa durum

- Hocanın istediği 24 zorunlu özelliğin (FR-01..24) hepsi ve isteğe bağlı **OPT-1** (giriş ve
  proje bazında rol) kodda ve testli: 136 test geçiyor.
- Her push'ta CI çalışıyor: `pytest`, `bandit` (kod güvenlik taraması), `pip-audit`
  (bağımlılık açıkları), `docker build`.
- Canlıda **FR-01..24**, **OPT-1** ve yeni arayüz var (release 20261211.5).
- `fix/small-improvements` dalında, henüz `main`'e merge edilmedi ve canlıda yok: e-posta ve
  güvenlik sorusuyla kayıt, daha sıkı kayıt kontrolleri, şifremi unuttum, **Account security**
  sayfası. Deploy edilince açılışta `users` tablosuna `email` sütunu eklenir.
- Demo hesapları: `demo.pm` (project manager), `demo.ba` (business analyst), `demo.qa`
  (QA analyst), hepsi "Demo project" içinde. Canlıda açıldı ve üç rol tarayıcıdan denendi
  (2026-12-11). Adımlar aşağıdaki "Demo hesapları" bölümünde. Bu hesapların güvenlik sorusu
  yok; şifre sıfırlama deploy edilince eklenmeli (aşağıda).
- VibeHub image scan: son build'de critical, high ve medium bulgu yok.

## Ne yaptık (sırayla)

| Tarih | Ne | Nerede |
|---|---|---|
| 2026-12-06 | FastAPI iskeleti, blok 1 (proje, epic), durum kuralları, Dockerfile, CI, README | PR #1 |
| 2026-12-06 | VibeHub image scan düzeltmesi (runtime image'dan pip çıktı), port 8080 | PR #1 |
| 2026-12-11 | libc açığı: Dockerfile'daki tarih satırı Debian güncellemelerini tazeliyor | PR #2 |
| 2026-12-11 | VibeHub'da ilk deploy (Postgres bağlı), web'e açıldı | VibeHub |
| 2026-12-11 | Blok 2–5: gereksinim, test case, sprint, test koşturma, canlı durum, pano, geçmiş, izlenebilirlik | PR #3, canlıda (release 20261211.4) |
| 2026-12-11 | OPT-1: giriş, kayıt, proje bazında rol (PM, business analyst, QA), Members sekmesi, gereksinim silme; tüm sayfalara yeni görünüm | PR #4, canlıda (release 20261211.5) |
| 2026-12-11 | Sprint, gereksinim ve test case listelerinde satırın herhangi bir yerine tıklayınca kayıt açılır | `main` |
| 2026-12-11 | Test case oluştururken gereksinim bağlama (isteğe bağlı, işaret kutuları) | `main` |
| 2026-12-11 | Test case silme (adımları, koşturmaları ve bağlantılarıyla birlikte) | `main` |
| 2026-12-11 | Test case sayfasında **Run history** butonu ve son üç koşuyu gösteren kart | `main` |
| 2026-12-14 | Kayıtta e-posta ve tek güvenlik sorusu; ad, kullanıcı adı, e-posta ve şifre sunucuda kontrol edilir | `fix/small-improvements` |
| 2026-12-14 | Şifremi unuttum: güvenlik sorusu ve yeni şifre; 15 dakikada 5 yanlış cevapta 15 dakika kilit; başarılı sıfırlama tüm oturumları kapatır | `fix/small-improvements` |
| 2026-12-14 | **Account security** sayfası: güvenlik sorusunu seçme veya değiştirme (mevcut şifre ister) | `fix/small-improvements` |

## Kod haritası: hangi blok nerede

Sunumda herkes kendi bloğunu anlatacak. Hoca "her satırı açıklayabilmelisiniz" dediği
için önce kendi bloğunuzun dosyalarını baştan sona okuyun.

| Blok | FR | Kod | Sayfalar | Testler |
|---|---|---|---|---|
| 1. Proje ve epic | 01–04 | `app/projects/` | `templates/projects/` | `tests/test_projects.py` |
| 2. Gereksinimler | 05–08 | `app/requirements/` | `templates/requirements/` | `tests/test_requirements.py` |
| 3. Test case'ler | 09–13 | `app/testcases/` | `templates/testcases/` | `tests/test_testcases.py` |
| 4. Sprint | 14–17 | `app/sprints/` | `templates/sprints/` | `tests/test_sprints.py` |
| 5. Koşturma ve canlı durum | 18–24 | `app/execution/`, `app/status.py` | `templates/execution/` | `tests/test_execution.py`, `tests/test_status.py` |
| OPT-1. Giriş ve roller | | `app/auth/` (`access.py`: kim neyi yapabilir; `validation.py`: kayıt ve şifre kuralları, güvenlik soruları; `recovery.py`: şifremi unuttum ve Account security) | `templates/auth/` | `tests/test_auth.py`, `tests/test_roles.py`, `tests/test_password_reset.py` |
| Ortak | | `app/main.py`, `app/db.py`, `app/common.py`, `app/config.py`, `app/web.py` | `templates/base.html` (tüm stil burada), `templates/_macros.html` | `tests/conftest.py`, `tests/helpers.py`, `tests/test_health.py`, `tests/test_schema_upgrade.py` |
| Altyapı | | `Dockerfile`, `.github/workflows/ci.yml`, `requirements*.txt`, `pyproject.toml` | | |

Her blok klasöründe iki dosya var: `models.py` (veritabanı tabloları) ve `routes.py`
(sayfalar: GET sayfayı gösterir, POST formu kontrol edip kaydeder).

## Sunum bölüşümü (öneri)

İsimleri siz yazın; ağırlık olarak dengeli olsun diye böyle önerdik:

| Kişi | Anlatacağı | Öne çıkarılacak noktalar |
|---|---|---|
| 1. Oğuz Kaan Kaya | Blok 1 + altyapı + OPT-1 | Arşivlenen proje salt okunur olur (sunucu 409 döner); epic'ler önceliğe göre sıralanır. Dockerfile: sabit base image, root olmayan kullanıcı, image'da pip yok. CI'daki dört kontrol. VibeHub: Postgres, `/healthz` ve `/readyz` probe'ları, kaynak limitleri, image scan kapısı. Ayarlar env'den gelir. OPT-1: rol tablosu tek yerde (`app/auth/access.py`); her istek sunucuda kontrol edilir, buton gizlemek yetmez (QA gereksinim silmeye çalışırsa 403). Şifre scrypt ile hash'lenir, oturum token'ının yalnızca hash'i veritabanında; çerez HttpOnly, SameSite=Lax, HTTPS'te Secure; başka siteden gelen form 403. |
| 2. Merve Uzun | Blok 2 + Blok 4 | Gereksinim bir epic'in altında; epic aynı projeden olmalı. Epic'e ve **hesaplanan** duruma göre filtre. Gereksinim sayfası bağlı testleri ve son sonuçlarını gösterir. Sprint tarihleri kontrol edilir; bir gereksinim birden fazla sprintte olabilir (bitmeyen iş sonraki sprinte geçer). Durumlar yalnız ileri gider: planned → active → closed; kapalı sprint değişmez (409). |
| 3. Helin Göçün | Blok 3 | Test case ↔ gereksinim çoktan çoğa bağlantı tablosu (`requirement_test_cases`). Adımların sırası `position` alanında; taşıma komşuyla yer değiştirir, silme numaraları yeniden sıralar. Kopya: adımlar ve bağlantılar gelir, koşturmalar gelmez (kopya "not run" başlar). |
| 4. Toprak Burkan Şayan | Blok 5 | Demonun kalbi. Kurallar `app/status.py`'de saf fonksiyonlar: bir adım failed → test failed; hepsi passed → passed; gereksinimin tüm testleri passed → verified, biri failed → failed, eksik varsa waiting. Durum hiçbir yerde saklanmaz, her sayfada `live_status.py` hesaplar; bu yüzden sonuç kaydedilince pano anında değişir. Koşturma adım metnini kopyalar, adım sonradan değişse de geçmiş bozulmaz. Pano ve izlenebilirlik görünümü. |

## Yapılacaklar

Teslimden önce:

- [x] Blok 2–5 PR'ı (#3) merge edildi, build ve deploy yapıldı (release 20261211.4), canlıda denendi.
- [x] OPT-1 PR'ı (#4) merge edildi, build ve deploy yapıldı (release 20261211.5). Canlıda başka
  siteden gelen form 403, sitenin kendi formu geçiyor.
- [x] Demo hesaplarını canlıda tarayıcıdan açın (aşağıda), üç hesapla girip rolleri bir kez deneyin.
- [ ] Herkes kendi bloğunun kodunu okusun; anlamadığı satırı grupta sorsun. README'deki AI kullanım günlüğünde "review pending" yazan yerleri inceleme bitince güncelleyin.
- [ ] FR-01..24 ifadelerini birlikte gözden geçirin (README tablosu). Brief'te tam liste yok, numaraları biz verdik; sunumda bunu söyleyin.
- [ ] Sunum slaytları: her kişi kendi bloğu için 1–2 slayt. Ekran görüntülerini canlı adresten alın.
- [ ] Demo provası (aşağıdaki senaryo), süre tutarak.
- [ ] AI kullanım günlüğü: AI aracı kullanan herkes README'deki tabloya kendi satırını eklesin (tarih, araç, iş, ne değiştirdik, aracın yaptığı bir hata).
- [ ] `fix/small-improvements` için PR açın, CI geçince merge edin; sonra build, logları okuyun, deploy. Deploy'dan sonra pod loglarında açılışın hatasız olduğuna bakın (`email` sütunu o anda eklenir).
- [ ] Deploy'dan sonra üç demo hesabına güvenlik sorusu ekleyin (aşağıda, "Demo hesapları").
- [ ] Teslimden hemen önce VibeHub'da critical ve high bulgu kalmadığını kontrol edin (hocanın tavsiyesi).

Zaman kalırsa (isteğe bağlı, not artırır):

- [x] OPT-1: giriş ve proje bazında rol; örneğin QA analyst gereksinim silemez, sunucu 403 döner.
- [ ] OPT-2: test sonucuna kanıt dosyası (boyut ve tür sınırı); restart'ta kaybolmaması için object storage.
- [ ] OPT-3: AI önerileri (öncelik, taslak test case, sprint özeti); kullanıcı kabul eder veya reddeder; API key kodda değil env'de.

Bilinen sınırlar (sunumda sorulursa):

- Şifre sıfırlama e-postayla değil, tek güvenlik sorusuyla (site e-posta göndermez; kayıttaki e-posta sıfırlamada kullanılmaz). Güvenlik sorusu zayıf bir sırdır (cevap tahmin edilebilir); önlemler: cevap düz yazı değil scrypt hash'i olarak saklanır, kullanıcı başına tek soru, 15 dakikada 5 yanlış cevaptan sonra 15 dakika kilit. Ayrıntı README'de, "Password reset".
- 2026-12-14'ten önce açılan hesapların (demo hesapları dahil) güvenlik sorusu yok; kullanıcı **Account security** sayfasından ekleyene kadar şifresini sıfırlayamaz. Site yöneticisi (admin) yok, başkası da sıfırlayamaz.
- Kullanıcı adı ve ad sonradan değiştirilemiyor.
- Sprint silinemiyor; hiçbir FR silme istemiyor. Gereksinim (OPT-1 örneği için), test case (adımları, koşturmaları ve bağlantılarıyla birlikte) ve adım silinebilir.
- OPT-1'den önce açılan projelerin üyesi yok, kimse görmüyor. Canlıda bu durumda tek proje, arşivlediğimiz smoke test projesi.
- Saatler UTC gösteriliyor.

## Çalışma şekli

```bash
git switch main
git pull
git switch -c feat/kisa-aciklama     # her iş kendi dalında
# değişiklik yap, sonra:
pytest                               # testler geçmeli
git add <dosyalar>
git commit -m "feat: ne yaptığını anlatan kısa cümle"
git push -u origin feat/kisa-aciklama
```

Sonra GitHub'da PR açın. CI yeşil olunca bir arkadaş inceleyip merge eder. VibeHub her
zaman `main`'den build alır: önce merge, sonra build, logları okuyun, sonra deploy.

Kurallar:

- VibeHub token'ını ve şifrenizi kimseyle paylaşmayın, asla commit etmeyin. `.mcp.json`
  git'e girmez (`.gitignore`'da). Build ve deploy yapacak kişi kendi token'ını kullanır.
- `DATABASE_URL`'i elle ayarlamayın; VibeHub Postgres'i bağlayınca kendisi verir.
- Veritabanı: tablolar açılışta `create_all` ile oluşur; migration aracı yok ve `create_all`
  var olan tabloyu değiştirmez. Mümkünse yeni tablo ekleyin. Var olan tabloya sütun eklemek
  gerekirse açılışta çalışan, tekrar çalışınca zararsız ayrı bir adım yazın
  (`app/db.py`'deki `ensure_user_email_column` örnek; `users.email`, 2026-12-14, grupla
  konuşuldu): sütun nullable ve default'suz olsun, Postgres ve SQLite için ayrı kontrol
  olsun, eski tablodan başlayan bir test olsun. Sütunu yeniden adlandırmayın, tipini
  değiştirmeyin, silmeyin: canlıdaki Postgres'te verisi var (CLAUDE.md, README "Design decisions").
- AI aracı kullandıysanız ürettiği her satırı okuyun, açıklayabildiğinizden emin olun,
  günlüğe yazın.

## Demo hesapları

| Kullanıcı adı | Tam ad | Demo project içindeki rol |
|---|---|---|
| `demo.pm` | Demo PM | Project manager (projeyi o açar) |
| `demo.ba` | Demo Analyst | Business analyst |
| `demo.qa` | Demo QA | QA analyst |

Canlıda tarayıcıdan açın (gizli pencere işinizi kolaylaştırır). Üçünün şifresi aynı olsun.
Yeni kayıt formu (deploy edildikten sonra) ayrıca e-posta ve bir güvenlik sorusu ister;
şifre 8–128 karakter, boşluksuz, en az bir küçük harf, bir büyük harf ve bir rakam içermeli.

1. `/register` sayfasında `demo.ba` hesabını açın, sağ üstten **Sign out**.
2. Aynısını `demo.qa` için yapın, **Sign out**.
3. `demo.pm` hesabını açın, çıkış yapmayın. **New project** ile "Demo project" oluşturun.
4. **Members** sekmesinde `demo.ba` kullanıcısını **Business analyst**, `demo.qa` kullanıcısını
   **QA analyst** olarak ekleyin.

Giriş e-postayla değil kullanıcı adıyla. Şifreyi repoya ya da bir dosyaya yazmayın; site
herkese açık.

Üç hesap şifre sıfırlamadan önce açıldığı için güvenlik soruları yok. Şifre sıfırlama deploy
edilince her hesapla bir kez girin, sağ üstteki **Account security** sayfasında bir soru
seçip cevaplayın ve mevcut şifreyi yazıp kaydedin. Cevapları da şifre gibi repoya veya bir
dosyaya yazmayın. Bu adımda şifre yazıldığı için bunu bir kişi yapsın; AI aracı canlı siteye
şifre yazmaz (CLAUDE.md).

## Demo senaryosu (hocanın istediği akış)

Canlı adreste, yaklaşık 5 dakika:

0. `demo.pm` ile girin (ya da **Create an account** ile yeni hesap açın; açan kişi oluşturduğu
   projenin project manager'ı olur).
1. **Projects → New project**: "Kütüphane uygulaması".
2. **Overview** sekmesi → **Add epic**: "Giriş", öncelik high.
3. **Requirements** sekmesi → **Add requirement**: "Kullanıcı e-posta ve şifreyle giriş yapar",
   kabul kriteri "Doğru şifre panoyu açar". Durumu **waiting** (henüz testi yok).
4. **Test cases** sekmesi → **Add test case**: "Doğru şifreyle giriş". Üç adım ekleyin
   (giriş sayfasını aç / bilgileri yaz / Sign in'e bas), sonra **Link** ile gereksinime bağlayın.
5. **Sprints** sekmesi → **Add sprint**: "Sprint 1" ve tarihler. Sprint sayfasında
   gereksinimi **Add to sprint**, sonra **Start sprint**. **Sprint board**: gereksinim
   **waiting** sütununda.
6. Test case sayfası → **Run this test**: adım 1 ve 2 passed, adım 3 failed, gerçek sonuç
   "Hata 500" → **Save run**.
7. **Sprint board**'u açın: gereksinim **failed** sütununa geçti. Bunu biz yazmadık,
   sonuçtan hesaplandı.
8. **Traceability** sekmesi: epic → gereksinim → test → adım → sonuç zinciri, "Hata 500"
   notuyla birlikte.
9. (İsteğe bağlı) Testi tekrar koşturun, hepsi passed → pano **verified** gösterir;
   **Run history** iki koşuyu da tutar, durumu en yenisi belirler.
10. **Roller (OPT-1)**: ikinci bir tarayıcıda (veya gizli pencerede) `demo.qa` ile girin (o
    zaten Demo project'te **QA analyst**; kendi projenizde PM onu **Members** sekmesinden ekler). QA kullanıcısıyla
    gereksinim sayfasında Edit ve Delete butonu yok; `/requirements/<id>/edit` adresine
    elle gidince **403** sayfası çıkar: "Your role in this project (QA analyst) cannot
    change requirements." Aynı kullanıcı testi koşturabilir; koşu onun adıyla kaydedilir.

Aynı akışı otomatik deneyen testler:
`tests/test_execution.py::test_one_failed_step_fails_the_test_requirement_and_board` ve
`tests/test_roles.py::test_qa_analyst_cannot_delete_a_requirement`.
