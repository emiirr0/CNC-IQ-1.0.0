# CNC-IQ uygulama ve doğrulama

## Aşamalar

1. **CNC-IQ v2 veri sözleşmesi:** 16-word Modbus haritası; 0–12 sensör telemetrisi, 13–15 PLC monitor yanıtı.
2. **Dijital ikiz:** 30 saniyelik yaklaşma/kesme/geri çekilme/boşta döngüsü, arıza ve anomali senaryoları.
3. **Kaynak kipleri:** simülasyon HTTP ingestion ve ayrı PLC Modbus collector. Varsayılan simülasyon PLC bağlantısı diye sunulmaz.
4. **Veri/API:** Alembic CNC alanları, makine durum, çevrim, alarmlar, telemetry, OEE, anomali endpoint'leri.
5. **PLC monitor:** OpenPLC v4 Structured Text heartbeat, E-stop/validity, titreşim, spindle yükü ve takım ömrü alarm mantığı; gerçek CNC-IQ v2 POU yüklemesi Runtime'da ayrı devreye alınır.
6. **Dashboard:** koyu endüstriyel React arayüzü, 12 CNC/OEE kartı, spindle trendi, kaynak işareti, alarm, çevrim ve anomali görünümü.
7. **Entegrasyon:** Docker Compose, mevcut OpenPLC/MySQL veri hacimlerini koruyarak API/simülatör/dashboard güncellemesi.
8. **Gerçek makine adaptörü:** daha ileri aşama, CNC kontrolörüne özgü read-only sürücü ve saha doğrulaması.

## Riskler

| Risk | Azaltım |
|---|---|
| Mevcut OpenPLC halen önceki 12-register enjeksiyon POU'sunu çalıştırıyor | Runtime servisi güncelleme sırasında korunur; CNC PLC modu açılmadan v2 program ve 16-word mapping Editor'da yüklenip doğrulanır |
| Simülasyon ile gerçek PLC kaynağı karışır | Ayrı ingress, API kaynak etiketi ve açık dashboard kip göstergesi |
| Modbus Holding Register protokol seviyesinde yazılabilir | API komut ucu yok, port loopback'te, PLC network ACL'iyle sınırlandırılır |
| OEE veri eksikliği | kalite %100 tahmini olduğu arayüzde açıklanır; daha sonra hurda/planlı duruş sinyali eklenir |
| Sentetik model sahaya uymaz | Isolation Forest yalnız gölge modda; CNC alanında etiketli saha örnekleriyle değerlendirmeden aksiyon yok |
| Sensör/Modbus kopması eski veriyi canlı gösterebilir | zaman aşımı, stale iletişim durumu ve son örnek yaşı |

## Testler

- Simülatör: deterministik ölçüm, 30 saniye çevrim fazı, register ölçekleri, valid/sensör arızası/E-stop ve yüksek titreşim/yük.
- API: CNC register çözme, ölçek, MySQL/SQLite kayıtları, simülatör token kontrolü, kaynak etiketi, alarm/çevrim ve OEE.
- PLC: normal, heartbeat timeout, simüle E-stop, sensör hatası, yüksek titreşim/yük, takım ömrü bitti senaryoları; OpenPLC v4 compile ve register round-trip.
- UI: source mode, CNC değerleri, alarm, stale bağlantı, geçmiş kayıtları ve mobil kırılımlar.
- Compose: config doğrulama ve servis sağlık kontrolü; runtime yüklemesi sonrası uçtan uca Modbus doğrulama.

Sanal testler gerçek makine güvenliği, iş parçası kalitesi veya saha kalibrasyonunun yerine geçmez.
