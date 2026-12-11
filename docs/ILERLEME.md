# İlerleme ve yapılacaklar (grup notu)

Son güncelleme: 2026-12-11. Bu belge grubun kendisi için: ne yaptık, kod nerede, sunumu
nasıl bölüşürüz, teslimden önce ne kaldı. Teknik ayrıntılar İngilizce olarak
[README](../README.md)'de.

Canlı adres: https://ceng413-220212020.okan-uni.atptech.services

## Kısa durum

- Hocanın istediği 24 zorunlu özelliğin (FR-01..24) hepsi ve isteğe bağlı **OPT-1** (giriş ve
  proje bazında rol) kodda ve testli: 98 test geçiyor.
- Her push'ta CI çalışıyor: `pytest`, `bandit` (kod güvenlik taraması), `pip-audit`
  (bağımlılık açıkları), `docker build`.
- Canlıda **FR-01..24**, **OPT-1** ve yeni arayüz var (release 20261211.5).
- Demo hesapları: `demo.pm` (project manager), `demo.ba` (business analyst), `demo.qa`
  (QA analyst), hepsi "Demo project" içinde. Canlıda açıldı ve üç rol tarayıcıdan denendi
  (2026-12-11). Adımlar aşağıdaki "Demo hesapları" bölümünde.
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
| OPT-1. Giriş ve roller | | `app/auth/` (`access.py`: kim neyi yapabilir) | `templates/auth/` | `tests/test_auth.py`, `tests/test_roles.py` |
| Ortak | | `app/main.py`, `app/db.py`, `app/common.py`, `app/config.py`, `app/web.py` | `templates/base.html` (tüm stil burada), `templates/_macros.html` | `tests/conftest.py`, `tests/helpers.py`, `tests/test_health.py` |
| Altyapı | | `Dockerfile`, `.github/workflows/ci.yml`, `requirements*.txt`, `pyproject.toml` | | |

Her blok klasöründe iki dosya var: `models.py` (veritabanı tabloları) ve `routes.py`
(sayfalar: GET sayfayı gösterir, POST formu kontrol edip kaydeder).

## Sunum bölüşümü (öneri)

İsimleri siz yazın; ağırlık olarak dengeli olsun diye böyle önerdik:

| Kişi | Anlatacağı | Öne çıkarılacak noktalar |
|---|---|---|
| 1. ______ | Blok 1 + altyapı + OPT-1 | Arşivlenen proje salt okunur olur (sunucu 409 döner); epic'ler önceliğe göre sıralanır. Dockerfile: sabit base image, root olmayan kullanıcı, image'da pip yok. CI'daki dört kontrol. VibeHub: Postgres, `/healthz` ve `/readyz` probe'ları, kaynak limitleri, image scan kapısı. Ayarlar env'den gelir. OPT-1: rol tablosu tek yerde (`app/auth/access.py`); her istek sunucuda kontrol edilir, buton gizlemek yetmez (QA gereksinim silmeye çalışırsa 403). Şifre scrypt ile hash'lenir, oturum token'ının yalnızca hash'i veritabanında; çerez HttpOnly, SameSite=Lax, HTTPS'te Secure; başka siteden gelen form 403. |
| 2. ______ | Blok 2 + Blok 4 | Gereksinim bir epic'in altında; epic aynı projeden olmalı. Epic'e ve **hesaplanan** duruma göre filtre. Gereksinim sayfası bağlı testleri ve son sonuçlarını gösterir. Sprint tarihleri kontrol edilir; bir gereksinim birden fazla sprintte olabilir (bitmeyen iş sonraki sprinte geçer). Durumlar yalnız ileri gider: planned → active → closed; kapalı sprint değişmez (409). |
| 3. ______ | Blok 3 | Test case ↔ gereksinim çoktan çoğa bağlantı tablosu (`requirement_test_cases`). Adımların sırası `position` alanında; taşıma komşuyla yer değiştirir, silme numaraları yeniden sıralar. Kopya: adımlar ve bağlantılar gelir, koşturmalar gelmez (kopya "not run" başlar). |
| 4. ______ | Blok 5 | Demonun kalbi. Kurallar `app/status.py`'de saf fonksiyonlar: bir adım failed → test failed; hepsi passed → passed; gereksinimin tüm testleri passed → verified, biri failed → failed, eksik varsa waiting. Durum hiçbir yerde saklanmaz, her sayfada `live_status.py` hesaplar; bu yüzden sonuç kaydedilince pano anında değişir. Koşturma adım metnini kopyalar, adım sonradan değişse de geçmiş bozulmaz. Pano ve izlenebilirlik görünümü. |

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
- [ ] Teslimden hemen önce VibeHub'da critical ve high bulgu kalmadığını kontrol edin (hocanın tavsiyesi).

Zaman kalırsa (isteğe bağlı, not artırır):

- [x] OPT-1: giriş ve proje bazında rol; örneğin QA analyst gereksinim silemez, sunucu 403 döner.
- [ ] OPT-2: test sonucuna kanıt dosyası (boyut ve tür sınırı); restart'ta kaybolmaması için object storage.
- [ ] OPT-3: AI önerileri (öncelik, taslak test case, sprint özeti); kullanıcı kabul eder veya reddeder; API key kodda değil env'de.

Bilinen sınırlar (sunumda sorulursa):

- Şifre sıfırlama yok (e-posta gönderimi yok); şifresini unutan yeni hesap açar ve PM onu projeye ekler.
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
- Yeni özellik yalnızca **yeni tablo** eklesin. Var olan bir tablonun kolonunu değiştirmek
  canlıdaki veritabanında migration gerektirir (README, Design decisions).
- AI aracı kullandıysanız ürettiği her satırı okuyun, açıklayabildiğinizden emin olun,
  günlüğe yazın.

## Demo hesapları

| Kullanıcı adı | Tam ad | Demo project içindeki rol |
|---|---|---|
| `demo.pm` | Demo PM | Project manager (projeyi o açar) |
| `demo.ba` | Demo Analyst | Business analyst |
| `demo.qa` | Demo QA | QA analyst |

Canlıda tarayıcıdan açın (gizli pencere işinizi kolaylaştırır). Üçünün şifresi aynı olsun:

1. `/register` sayfasında `demo.ba` hesabını açın, sağ üstten **Sign out**.
2. Aynısını `demo.qa` için yapın, **Sign out**.
3. `demo.pm` hesabını açın, çıkış yapmayın. **New project** ile "Demo project" oluşturun.
4. **Members** sekmesinde `demo.ba` kullanıcısını **Business analyst**, `demo.qa` kullanıcısını
   **QA analyst** olarak ekleyin.

Giriş e-postayla değil kullanıcı adıyla. Şifreyi repoya ya da bir dosyaya yazmayın; site
herkese açık.

`scripts/create_demo_accounts.py` aynı kurulumu yerel kopyada (`http://127.0.0.1:8000`) tek
komutla yapar. Canlı sitede çalışmaz: sitenin önündeki Cloudflare tarayıcı olmayan istekleri
uygulamaya ulaşmadan reddeder ("error code: 1010").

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
