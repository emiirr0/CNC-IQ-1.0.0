# FastAPI ve MySQL

## Kaynak kipleri

- `TELEMETRY_MODE=simulation` (varsayılan): simulator API'ye `X-Simulator-Token` ile örnek yollar. Collector Modbus'u okumaz, PLC iletişimi `not_selected` döner ve örnek `source=simulation` ile kaydedilir.
- `TELEMETRY_MODE=simulation_plc`: dijital ikiz Modbus üzerinden simüle işaretli CNC register'ları yazar; API Modbus'tan okur ve PLC bağlantısını ayrıca raporlar.
- `TELEMETRY_MODE=plc`: simulator yazıcısı çalışmaz; API Modbus TCP Holding Register 0–15'i gerçek PLC kaynağından okur. CNC-IQ v2 PLC programı ve 16 register mapping gereklidir.

Kipler arasında geçiş, container'ları yeniden başlatarak yapılır. Dashboard kaynak işaretini API'den alır, örnek sayısını PLC bağlantı göstergesi gibi kullanmaz.

## HTTP uçları — `/api/v1`

| Metot | Yol | Amaç |
|---|---|---|
| GET | `/health` | kip ve PLC iletişim durumu |
| GET | `/health/ready` | MySQL hazır olma kontrolü |
| GET | `/auth/me` | OIDC özne ve roller |
| GET | `/machines` | makine listesi ve veri sağlayıcı |
| GET | `/machines/{id}/status` | telemetri kaynağı, güncellik, PLC ve makine durumu |
| GET | `/machines/{id}/telemetry` | CNC telemetri geçmişi, zaman filtresi ve limit |
| GET | `/machines/{id}/telemetry.csv` | sınırlandırılmış ve denetim kaydına alınan CSV dışa aktarımı |
| GET | `/machines/{id}/cycles` | üretim çevrimleri |
| GET | `/machines/{id}/cycles.csv` | sınırlandırılmış çevrim CSV dışa aktarımı |
| GET | `/machines/{id}/oee` | availability, performance, quality ve OEE tahmini |
| GET | `/alarms` | alarm geçmişi/açık alarmlar |
| POST | `/alarms/{id}/acknowledge` | operatörün gördüğünü kaydeder; PLC alarmını sıfırlamaz |
| GET | `/anomalies` | Isolation Forest uyarıları |
| POST | `/ai/insights` | sınırlandırılmış salt-okunur AI analizi |
| POST | `/internal/simulation-sample` | token korumalı, yalnız simülasyon kipinde örnek alımı |
| WebSocket | `/stream` | son makine durumu |

Makine komutu veya register yazma HTTP ucu yoktur. E-stop ve fiziksel hareket kontrolü PLC/emniyet devrelerinde kalır.

## Tablolar

| Tablo | İçerik |
|---|---|
| `machines` | makine tanımı, sağlayıcı tipi |
| `telemetry_samples` | devir, ilerleme, X/Y/Z, yük, takım ömrü, çevrim, durum, titreşim, coolant, sayaç, kalite, kaynak ve ham register'lar |
| `production_cycles` | başlayan/biten çevrim ve sonuç |
| `alarms` | PLC ve simülasyon alarm geçişleri |
| `anomaly_events` | model sürümü, skor ve CNC özellikleri |
| `command_requests` | ilerideki denetim kaydı; şu an kontrol ucu yok |
| `machine_configurations` | register-map sürümü ve toplama ayarları |
| `audit_events` | aktör, dışa aktarım/alarm/AI eylemi ve zaman bilgisi |

`0002_cnc_telemetry` migration'ı CNC alanlarını ekler; `0003_cycle_provenance` çevrim kaynak alanını ekler ve `0004_reconcile_simulation_cycles` rollout sırasında CNC simülatöründen gelen kayıtları ayırt eder. Eski çevrimler/ölçüm kolonları silinmez, legacy olarak etiketlenir. OEE legacy çevrimleri dışarıda tutar ve hurda sinyali olmadığı için quality bileşenini tahmin olarak döndürür.
