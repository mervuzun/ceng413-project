# İlerleme ve yapılacaklar (grup notu)

Son güncelleme: 2026-12-11. Bu belge grubun kendisi için: ne yaptık, kod nerede, sunumu
nasıl bölüşürüz, teslimden önce ne kaldı. Teknik ayrıntılar İngilizce olarak
[README](../README.md)'de.

Canlı adres: https://ceng413-220212020.okan-uni.atptech.services

## Kısa durum

- Hocanın istediği 24 zorunlu özelliğin (FR-01..24) hepsi kodda ve testli: 66 test geçiyor.
- Her push'ta CI çalışıyor: `pytest`, `bandit` (kod güvenlik taraması), `pip-audit`
  (bağımlılık açıkları), `docker build`.
- VibeHub'da yayında olan sürüm şu an **yalnızca blok 1**. Blok 2–5'i içeren PR merge
  edilip VibeHub'da `main`'den build ve deploy yapılınca hepsi canlıya çıkar.
- VibeHub image scan: son build'de critical, high ve medium bulgu yok.

## Ne yaptık (sırayla)

| Tarih | Ne | Nerede |
|---|---|---|
| 2026-12-06 | FastAPI iskeleti, blok 1 (proje, epic), durum kuralları, Dockerfile, CI, README | PR #1 |
| 2026-12-06 | VibeHub image scan düzeltmesi (runtime image'dan pip çıktı), port 8080 | PR #1 |
| 2026-12-11 | libc açığı: Dockerfile'daki tarih satırı Debian güncellemelerini tazeliyor | PR #2 |
| 2026-12-11 | VibeHub'da ilk deploy (Postgres bağlı), web'e açıldı | VibeHub |
| 2026-12-11 | Blok 2–5: gereksinim, test case, sprint, test koşturma, canlı durum, pano, geçmiş, izlenebilirlik | `feat/blocks-2-5` PR'ı |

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
| Ortak | | `app/main.py`, `app/db.py`, `app/common.py`, `app/config.py`, `app/web.py` | `templates/base.html`, `templates/_macros.html` | `tests/conftest.py`, `tests/helpers.py`, `tests/test_health.py` |
| Altyapı | | `Dockerfile`, `.github/workflows/ci.yml`, `requirements*.txt`, `pyproject.toml` | | |

Her blok klasöründe iki dosya var: `models.py` (veritabanı tabloları) ve `routes.py`
(sayfalar: GET sayfayı gösterir, POST formu kontrol edip kaydeder).

## Sunum bölüşümü (öneri)

İsimleri siz yazın; ağırlık olarak dengeli olsun diye böyle önerdik:

| Kişi | Anlatacağı | Öne çıkarılacak noktalar |
|---|---|---|
| 1. ______ | Blok 1 + altyapı | Arşivlenen proje salt okunur olur (sunucu 409 döner); epic'ler önceliğe göre sıralanır. Dockerfile: sabit base image, root olmayan kullanıcı, image'da pip yok. CI'daki dört kontrol. VibeHub: Postgres, `/healthz` ve `/readyz` probe'ları, kaynak limitleri, image scan kapısı. Ayarlar env'den gelir. |
| 2. ______ | Blok 2 + Blok 4 | Gereksinim bir epic'in altında; epic aynı projeden olmalı. Epic'e ve **hesaplanan** duruma göre filtre. Gereksinim sayfası bağlı testleri ve son sonuçlarını gösterir. Sprint tarihleri kontrol edilir; bir gereksinim birden fazla sprintte olabilir (bitmeyen iş sonraki sprinte geçer). Durumlar yalnız ileri gider: planned → active → closed; kapalı sprint değişmez (409). |
| 3. ______ | Blok 3 | Test case ↔ gereksinim çoktan çoğa bağlantı tablosu (`requirement_test_cases`). Adımların sırası `position` alanında; taşıma komşuyla yer değiştirir, silme numaraları yeniden sıralar. Kopya: adımlar ve bağlantılar gelir, koşturmalar gelmez (kopya "not run" başlar). |
| 4. ______ | Blok 5 | Demonun kalbi. Kurallar `app/status.py`'de saf fonksiyonlar: bir adım failed → test failed; hepsi passed → passed; gereksinimin tüm testleri passed → verified, biri failed → failed, eksik varsa waiting. Durum hiçbir yerde saklanmaz, her sayfada `live_status.py` hesaplar; bu yüzden sonuç kaydedilince pano anında değişir. Koşturma adım metnini kopyalar, adım sonradan değişse de geçmiş bozulmaz. Pano ve izlenebilirlik görünümü. |

## Yapılacaklar

Teslimden önce:

- [ ] `feat/blocks-2-5` PR'ını en az bir kişi incelesin (GitHub'da "Files changed"), CI yeşilse merge edin.
- [ ] Merge'den sonra VibeHub'da `main`'den build, logları kontrol, sonra deploy. Canlı adreste demo senaryosunu bir kez deneyin.
- [ ] Herkes kendi bloğunun kodunu okusun; anlamadığı satırı grupta sorsun. README'deki AI kullanım günlüğünde "review pending" yazan yerleri inceleme bitince güncelleyin.
- [ ] FR-01..24 ifadelerini birlikte gözden geçirin (README tablosu). Brief'te tam liste yok, numaraları biz verdik; sunumda bunu söyleyin.
- [ ] Sunum slaytları: her kişi kendi bloğu için 1–2 slayt. Ekran görüntülerini canlı adresten alın.
- [ ] Demo provası (aşağıdaki senaryo), süre tutarak.
- [ ] AI kullanım günlüğü: AI aracı kullanan herkes README'deki tabloya kendi satırını eklesin (tarih, araç, iş, ne değiştirdik, aracın yaptığı bir hata).
- [ ] Teslimden hemen önce VibeHub'da critical ve high bulgu kalmadığını kontrol edin (hocanın tavsiyesi).

Zaman kalırsa (isteğe bağlı, not artırır):

- [ ] OPT-1: giriş ve proje bazında rol; örneğin QA analyst gereksinim silemez, sunucu 403 döner.
- [ ] OPT-2: test sonucuna kanıt dosyası (boyut ve tür sınırı); restart'ta kaybolmaması için object storage.
- [ ] OPT-3: AI önerileri (öncelik, taslak test case, sprint özeti); kullanıcı kabul eder veya reddeder; API key kodda değil env'de.

Bilinen sınırlar (sunumda sorulursa):

- Giriş (login) yok; herkes her şeyi yapabilir. Bu OPT-1'in konusu.
- Gereksinim, test case ve sprint silinemiyor; hiçbir FR silme istemiyor. Adım silinebilir.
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

## Demo senaryosu (hocanın istediği akış)

Canlı adreste, yaklaşık 5 dakika:

1. **Projects → New project**: "Kütüphane uygulaması".
2. **Epics** sekmesi → **Add epic**: "Giriş", öncelik high.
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

Aynı akışı otomatik deneyen test:
`tests/test_execution.py::test_one_failed_step_fails_the_test_requirement_and_board`.
