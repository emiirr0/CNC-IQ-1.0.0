# CNC-IQ PLC değişkenleri ve Modbus haritası

Hedef OpenPLC Runtime v4.3.0'dır. Harita adresleri 0 tabanlı Holding Register PDU offset'idir; offset 0, 40001 olarak gösterilir. CNC-IQ v2 toplam 16 adet `%QW` register kullanır. Simülasyon modu Modbus'a yazmaz; örnekleri API'ye `source=simulation` olarak yollar. `TELEMETRY_MODE=plc` seçildiğinde simülatör Modbus TCP üzerinden yalnız sensör alanını yazar ve API aynı haritadan PLC yanıtını okur. Gerçek PLC modu için v2 Structured Text programı OpenPLC Runtime'a yüklenmiş olmalıdır.

## Sensör alanı — offset 0–12

| Offset | PLC değişkeni | Ölçek | Birim | Aralık/Not |
|---:|---|---:|---|---|
| 0 | `SpindleRpm` | 1 | rpm | 0–65535 |
| 1 | `FeedRate` | 1 | mm/dk | 0–65535 |
| 2 | `XPosition` | 0.1 | mm | UINT pozitif pozisyon |
| 3 | `YPosition` | 0.1 | mm | UINT pozitif pozisyon |
| 4 | `ZPosition` | 0.1 | mm | UINT pozitif pozisyon |
| 5 | `SpindleLoad` | 0.1 | % | 0–100% |
| 6 | `ToolLife` | 1 | dakika | kalan ömür |
| 7 | `CycleTime` | 1 | saniye | geçerli çevrim süresi |
| 8 | `MachineStatus` | enum | — | 0 stopped, 1 idle, 2 running, 3 alarm |
| 9 | `SensorStatus` | bit mask | — | bit 0 valid; bit 1 sensor fault; bit 2 heartbeat; bit 3 simulated E-stop; bit 4 simulation provenance |
| 10 | `Vibration` | 0.01 | mm/s RMS | PLC alarm eşiği >4.50 mm/s |
| 11 | `CoolantTemperature` | 0.1 | °C | coolant tank |
| 12 | `ProductionCounter` | 1 | parça | tamamlanan iş sayısı |

## PLC gözlem çıkışları — offset 13–15

| Offset | PLC değişkeni | Anlam |
|---:|---|---|
| 13 | `PlcReady` | 0/1, monitor hazır |
| 14 | `PlcAlarmCode` | 0 normal; 1001 E-stop; 1002 veri geçersiz; 1003 sensör arızası; 1004 heartbeat timeout; 1101 titreşim; 1102 yük; 1103 takım ömrü |
| 15 | `PlcState` | 0 durdu; 1 izleme hazır; 2 alarm |

Offset 13–15 PLC tarafından yazılır. Hareket komutu, spindle çıkışı ve fiziksel E-stop Modbus/API üzerinden sürülmez. Emniyet kilitleri ve makine kontrolü PLC/sertifikalı emniyet devrelerinde kalır. Bu örnek PLC programı yalnız izleme ve uyarı üretir.

## Modlar ve başlangıç

- Compose varsayılanı `TELEMETRY_MODE=simulation` değeridir. Dijital ikiz HTTP ile örnek yollar; dashboard simülasyonu ve PLC'nin seçilmediğini ayrı gösterir.
- `TELEMETRY_MODE=simulation_plc` dijital ikiz verisini Modbus üzerinden OpenPLC'ye yazar. Simüle kaynak biti taşınır; dashboard bunu gerçek sensör verisi gibi göstermeden ayrıca PLC bağlantısını bildirir.
- `TELEMETRY_MODE=plc` simülatör yazıcısını durdurur; API yalnız register okur. Gerçek CNC kaynağını ve v2 POU'yu kurup `.env` içinde bu modu seçin.
- PLC modlarına geçmeden önce `plc/src/monitoring.st` programını OpenPLC Editor ile hedef Runtime'a yükleyin ve Holding Register mapping genişliğini 16 yapın. V2 haritasını desteklemeyen eski Runtime/POU ile CNC telemetrisi okunamaz.
- Yerel Compose portları loopback adresine bağlıdır. PLC register'ları Holding Register olduğu için protokol katmanında yazılabilir; ağ erişimini sınırlı tutun. Uygulamada komut endpoint'i yoktur.
