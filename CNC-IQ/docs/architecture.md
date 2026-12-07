# CNC-IQ sistem mimarisi

## Bileşenler

```text
Simulation mode:
CNC digital twin ── authenticated HTTP sample ──> FastAPI ──> MySQL
                                                       ├──> alarm / cycle / OEE
                                                       └──> React dashboard

PLC mode:
CNC sensor source ── Modbus TCP ──> OpenPLC Runtime v4
                                         │ Holding Registers 0–15
                                         └── Modbus TCP read ──> FastAPI ──> MySQL ──> dashboard
```

Compose varsayılanı HTTP simülasyon modudur. Opsiyonel `simulation_plc` modu dijital ikizi Modbus üzerinden geçirir ve simülasyon provenance bitini korur; gerçek `plc` modunda simülatör writer durur. Örnekler kaynak etiketiyle kaydedilir, PLC iletişimi ayrı raporlanır. PLC modu yalnız CNC-IQ v2 16-register POU yüklenmiş Runtime ile kullanılır.

## Güvenlik ve çalışma sınırları

- FastAPI simülatör örneklerini sabit zamanlı token başlığıyla doğrular; route yalnız simülasyon modunda açıktır.
- PLC modu Modbus TCP'den 16 Holding Register okur; simülatör yalnız offset 0–12 sensör alanına yazar. Offset 13–15 izleme PLC yanıtıdır.
- Motion, spindle çıkışı ve fiziksel acil durdurma komutu API'de yoktur. POU yalnız alarm/izleme mantığı içerir.
- Modbus ve UI portları yerel geliştirme için loopback'e yayımlanır.
- Anomali modeli yalnız telemetriyi puanlar; kontrol döngüsüne yazmaz.

## OEE ve analiz

OEE availability bileşeni makine durum örneklerinden; performance şimdilik planlı çevrim referansından; quality hurda sinyali olmadığı için %100 varsayımından türetilir. Bu yüzden sonuç operasyonel sertifika veya üretim raporu değil, gösterim amaçlı tahmindir. Isolation Forest spindle yükü, titreşim, devir ve soğutma sıcaklığını kullanır.
