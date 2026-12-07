# CNC spindle anomali tespiti

`services/anomaly` scikit-learn Isolation Forest ile spindle yükü, titreşim, devir ve soğutma sıcaklığını gölge modda puanlar. Baseline 30 saniyelik CNC simülatörünün normal kesim profillerinden üretilir; model sürümü `cnc-iforest-v1` olarak kaydedilir. Anomali olayları MySQL'e yazılır, makine kontrolü üretmez.

Model sentetik CNC verisiyle eğitilir; gerçek üretimden toplanan etiketli verilerle doğrulanmadan kestirimci bakım kararı olarak kullanılmamalıdır. Uyarılar PLC alarm register'ından ayrı analiz kaydıdır.

Elle eğitim:

```powershell
cd services/anomaly
python -m pip install -e .
$env:PYTHONPATH = 'src;..\simulator\src'
python -m cnciq_anomaly.train --samples 1000 --output models/cnc-iforest.joblib
```

Compose, modeli ilk API açılışında `/data/cnc-iforest.joblib` konumunda üretir ve model hacminde saklar.
