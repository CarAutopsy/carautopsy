# NEXUS intake register delta 2 (#249-#259, 2026-12-05)

Research-only. No catalog, country-pack, engine or guard changes. Nothing promoted to production.

- packet method from an empty temp dir; lead qwen -m qwen4-max, cross-check opencode run -m deepseek/deepseek-v4-pro; verdicts advisory; lead verdict decides
- LOCAL_ONLY payloads hashed locally only; content not read, not sent to any model
- Trial 2: all seven Trial 2 gaps remain OPEN; no audited payload closes any of them

| Issue | Decision | qwen4-max | deepseek-v4-pro | Payload SHA-256 |
|---|---|---|---|---|
| #249 | REJECTED | REJECT | ACCEPT_WITH_CAVEATS | `35e43b25f439a6487cc4a9deb70fddc4ecf55a25c1f2cf34691e2e1ce76d4586` |
| #250 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `1f754281d45fe020dcc780b6f1fe91a7e4fa1cfd127347c735f3867d92b04c1a` |
| #251 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `b161c45898ebd8d356d6c61c00d2db6c12f2610a289d75c2c1f0f5db2630bb60` |
| #252 | NEEDS_OWNER | not sent | not sent (LOCAL_ONLY) | `93552f281e6484b8814d440eb0bc8bc7a97549138aec7076a1e8b708616ddc27` |
| #253 | NEEDS_OWNER | not sent | not sent (LOCAL_ONLY) | `7a24c692f8022fc5a70420f7dd45440595f0ec30aa254afe79e6f0c5e61cfc00` |
| #254 | REJECTED | REJECT | ACCEPT_WITH_CAVEATS | `3c01da6f20e164304a2e23bbb77817554a2415008b213c31db3e3b188406e33f` |
| #255 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `30aad5676ffe247cdbedf6bef0a35fa2360e2f1b75d4c7711b66cd1b6b18a3e2` |
| #256 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `cfd7f709bfe2aac6f8ad14b23c46d9a02c4e797f096394e8b2b59433078e16c3` |
| #257 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `4cf94a533dbc2011585f9b18cfeb76de212bb8c2fb6ba6b6bf758950cbc04f17` |
| #258 | ACCEPTED_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | `35a4977ee333c529d430dce0530b0f79bcd1f24142a76ce2c8f076063aeb195e` |
| #259 | NEEDS_OWNER | not sent | not sent (LOCAL_ONLY) | `56d263fb7ecdae8e0115e1a4122d3da5b3c4f020a84f7cc4ca851d6f12641a56` |
