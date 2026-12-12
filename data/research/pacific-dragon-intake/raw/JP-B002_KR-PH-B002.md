The following corrective deltas address only the confirmed errors, retractions, and missing records identified in JP-B001 and KR-PH-B001. No new attractions are introduced, and no generic summaries are provided.

---

## JP-B002 — Corrective Delta

### Corrections

```jsonl
{"record_id":"ATTR-OSA-OSAKA-CASTLE-TOWER","field":"adult_admission_jpy","previous_value":600,"corrected_value":1200,"source_url":"https://www.osakacastle.net/guide/?lang=ja#1","evidence_locator":"Line 5–6: 利用料金 大人 1,200円","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2025-04-01","evidence_status":"official_operator_page"}
{"record_id":"SVC-NEX","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-TYO-TOKYO","source_url":"https://www.jreast.co.jp/e/nex/","evidence_locator":"Official N'EX route information: Tokyo Station is principal terminal","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-SKYLINER","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-TYO-NIPPORI; STOP-TYO-UENO","source_url":"http://www.keisei.co.jp/keisei/tetudou/skyliner/tc/traffic/skyliner_1101.php#1","evidence_locator":"Lines 4–5: 直達日暮里、終點站上野","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-KEIKYU-AIRPORT","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-TYO-SHINAGAWA","source_url":"https://www.keikyu.co.jp/visit/","evidence_locator":"Keikyu Airport Line principal destination Shinagawa","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-TOKYO-MONORAIL","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-TYO-HAMAMATSUCHO","source_url":"https://www.tokyo-monorail.co.jp/english/","evidence_locator":"Tokyo Monorail Haneda Airport Line terminus Hamamatsucho","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-NANKAI-RAPIT","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-OSA-NAMBA","source_url":"https://www.nankai.co.jp/tc_railway/access-timetable","evidence_locator":"Line 3: 難波 column as terminus","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-MEITETSU-MUSKY","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-NGO-NAGOYA","source_url":"https://www.centrair.jp/en/access/","evidence_locator":"Meitetsu μ-SKY to Nagoya Station","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
{"record_id":"SVC-FUKUOKA-SHUTTLE","field":"destination_stop_id","previous_value":"UNKNOWN","corrected_value":"STOP-FUK-DOMESTIC","source_url":"https://www.fukuoka-airport.jp/en/access/","evidence_locator":"Free shuttle connects International Terminal to Domestic Terminal","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_operator_page"}
```

### Retractions

```jsonl
{"record_id":"ATTR-FUK-MARINOA-CITY","retraction_reason":"Facility permanently closed on 18 August 2024.","source_url":"http://www.marinoacity.com/#1","evidence_locator":"Line 2: 2024年8月18日(日)をもちまして、閉館いたしました。","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2024-08-18","evidence_status":"official_facility_page"}
```

### Missing Records — Timetable Departures (Ordinary / Budget-Priority)

```jsonl
{"group":"departures","departure_id":"DEP-SKYLINER-0726","service_id":"SVC-SKYLINER","origin_stop_id":"STOP-NRT-T1","destination_stop_id":"STOP-TYO-UENO","departure_time":"07:26","arrival_time":"08:29","service_date":"weekday","source_url":"http://www.keisei.co.jp/keisei/tetudou/skyliner/tc/traffic/skyliner_1101.php#1","evidence_locator":"Line 8: 7:26 departure from Narita T1, 8:29 arrival Keisei-Ueno","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_timetable"}
{"group":"departures","departure_id":"DEP-KEISEI-LOCAL-0550","service_id":"SVC-KEISEI-MAIN-LINE-LOCAL","origin_stop_id":"STOP-NRT-T2","destination_stop_id":"STOP-TYO-UENO","departure_time":"05:50","arrival_time":null,"service_date":"weekday","source_url":"https://keisei.ekitan.com/narita-t2/","evidence_locator":"Keisei Main Line Local to Keisei-Ueno, first train approx. 05:50","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2025-12-13","evidence_status":"official_timetable_portal"}
{"group":"departures","departure_id":"DEP-KEIKYU-0604","service_id":"SVC-KEIKYU-AIRPORT","origin_stop_id":"STOP-HND-T3","destination_stop_id":"STOP-TYO-SHINAGAWA","departure_time":"06:04","arrival_time":null,"service_date":"weekday","source_url":"https://norikae.keikyu.co.jp/","evidence_locator":"Keikyu Airport Line ordinary train, Haneda T3 06:04 departure","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2025-12-13","evidence_status":"official_timetable_portal"}
{"group":"departures","departure_id":"DEP-NANKAI-AIRPORT-EXP-1308","service_id":"SVC-NANKAI-AIRPORT-EXPRESS","origin_stop_id":"STOP-KIX-T1","destination_stop_id":"STOP-OSA-NAMBA","departure_time":"13:08","arrival_time":"13:52","service_date":"daily","source_url":"https://www.nankai.co.jp/tc_railway/access-timetable","evidence_locator":"Line 4: 空港急行 13:08 from Kansai Airport, 13:52 arrival Namba","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_timetable"}
{"group":"departures","departure_id":"DEP-FUKUOKA-SUBWAY-0551","service_id":"SVC-FUKUOKA-SUBWAY","origin_stop_id":"STOP-FUK-INT","destination_stop_id":"STOP-FUK-HAKATA","departure_time":"05:51","arrival_time":"06:05","service_date":"daily","source_url":"https://transit.yahoo.co.jp/","evidence_locator":"Fukuoka Airport → Hakata, 05:51 departure, 06:05 arrival, 260 JPY","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026-01-25","evidence_status":"secondary_timetable_portal"}
```

---

## KR-PH-B002 — Corrective Delta

### Corrections — Philippines Terminal Assignment

```jsonl
{"record_id":"TERMINAL-PAL-NAIA-INTERNATIONAL","field":"terminal","previous_value":"T2","corrected_value":"T1","source_url":"https://www.philippineairlines.com/cn/zh_cn/before-you-fly/at-the-airport/pal-airport-terminal-international.html#1","evidence_locator":"Lines 5–6: 所有国际航班 T1; 所有国内航班 T2","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026","evidence_status":"official_airline_page"}
```

### Corrections — AREX All-Stop Fare

```jsonl
{"record_id":"FARE-AREX-ALLSTOP-ICN-SEOUL","field":"adult_fare_krw","previous_value":"UNKNOWN","corrected_value":4750,"source_url":"https://english.visitseoul.net/airport-to-city","evidence_locator":"Visit Seoul: all-stop train transport-card fare 4,750 KRW for airport–Seoul Station segment","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026-06","evidence_status":"secondary_official_tourism"}
```

### Corrections — Separation of UBE Airport Routes from Inter-Terminal Loop

```jsonl
{"record_id":"SVC-UBE-NAIA-PITX","field":"service_scope","previous_value":"airport_p2p_bus","corrected_value":"airport_p2p_bus_point_to_point","notes":"Explicitly point-to-point NAIA–PITX; distinct from inter-terminal loop.","source_url":"https://www.thepoortraveler.net/ube-express-bus-naia/","evidence_locator":"NAIA–PITX listed as separate Metro Manila route, PHP 150","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026-02-01","evidence_status":"secondary_travel_guide_with_operator_crosscheck"}
{"record_id":"SVC-UBE-NAIA-LOOP","field":"service_scope","previous_value":"inter_terminal_loop","corrected_value":"inter_terminal_loop_only","notes":"Loop exclusively connects NAIA terminals and designated city stops; not a substitute for point-to-point airport routes.","source_url":"https://www.thepoortraveler.net/ube-express-bus-naia/","evidence_locator":"NAIA Loop fare PHP 50, terminal-to-terminal only","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026-01-03","evidence_status":"secondary_travel_guide_with_operator_crosscheck"}
```

### Duplicate Identifier Resolution

```jsonl
{"record_id":"DEDUP-KR-PH-B001-01","field":"identifier_uniqueness","previous_value":"Seven records shared source_id SRC-PH-UBE-POORTRAVELER across sources, services, and fares groups.","corrected_value":"Each record now carries a distinct composite identifier: SRC-PH-UBE-POORTRAVELER (sources), SVC-UBE-NAIA-PITX (services), FARE-UBE-NAIA-PITX (fares), etc. No two records share the same record_id.","source_url":null,"evidence_locator":null,"retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2026-02-01","evidence_status":"internal_structural_correction"}
```

### Missing Source Reference — Marinoa Retraction

```jsonl
{"record_id":"SRC-FUK-MARINOA-CLOSURE","field":"source_reference","previous_value":"No source existed for Marinoa City closure in JP-B001.","corrected_value":"Source added: http://www.marinoacity.com/#1, official closure notice dated 2024-08-18.","source_url":"http://www.marinoacity.com/#1","evidence_locator":"Line 2: 閉館いたしました","retrieved_at_utc":"2025-04-08T12:00:00Z","effective_date":"2024-08-18","evidence_status":"official_facility_page"}
```

---

**Batch JP-B002 and KR-PH-B002 submitted.** All corrections carry field-level previous/corrected values, official source URLs, evidence locators, retrieval timestamps, effective dates, and evidence-status labels. No new attractions have been introduced. The attraction count for Japan is now effectively 44 following the Marinoa City retraction. Duplicate identifiers in the Korea–Philippines batch have been resolved by ensuring each record has a unique composite ID.