# NEXUS intake register 2026-12-05

Research-only. No catalog, country-pack or publication-guard change. Worker verdicts are advisory.

## Trial 2 gaps (all still OPEN)

- Mercedes CLA continuous power: OPEN (candidate #215)
- Mercedes GLA continuous power: OPEN (no evidence)
- Mercedes GLC continuous power: OPEN (candidate #210)
- Mercedes EQS continuous power: OPEN (#215 says extraction pending)
- A 180 d / A 220 d AT net price: OPEN (no evidence)
- Tesla Model Y M1 + max permissible mass: OPEN (M1 stated #229; mass absent)
- Skoda Elroq M1 + max permissible mass: OPEN (M1 stated #229; mass absent)

## Counts

- NEW_USEFUL: 30
- OUT_OF_SCOPE: 57
- NEEDS_OWNER: 69
- ALREADY_DIGESTED: 6
- DUPLICATE: 1

## Items (gap-relevant first)

| # | bucket | topic | LOCAL_ONLY | payload SHA-256 | qwen4-max | deepseek-v4-pro | note |
|---|---|---|---|---|---|---|---|
| 210 | NEW_USEFUL | vehicle specs |  | `2e53c85c5f0c52c97c733382b4c39ea7b0f37ea539e04724fdd2574d4b5efbba` | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | GLC continuous power: CANDIDATE Nenndauerleistung 180/265/265 kW (GLC 250/300/400), payload itself flags basis unresolved; NOT closed |
| 215 | NEW_USEFUL | vehicle specs |  | `b51ecd9b093045bba19fcb9f56e3539c023d932f4c7e43d799a8d47096273938` | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | CLA continuous 30-min power: CANDIDATE 135/145/145/200 kW (CLA 200/250/250+/350 4MATIC), source mercedes-benz.at overview page, no quoted row; NOT closed - needs AT price-list/CoC row |
| 228 | NEW_USEFUL | vehicle specs |  | `d2d6d4119a3076387a8463bc2f62d987ab74ba248e05b6dc6b5deb7fd87e7e84` | ACCEPT_WITH_CAVEATS | ACCEPT_WITH_CAVEATS | Skoda Elroq: 30-min power 70 kW and AT list prices; no max permissible mass; gap NOT closed |
| 229 | NEW_USEFUL | vehicle specs |  | `5bdb635323396f0505ab99c07382d6c56aaf1bfb35db85390eed5715d03795cc` | REJECT | ACCEPT_WITH_CAVEATS | Lead-verified variant contamination: Model Y Standard RWD identity uses OeAMTC Maximum Range sources; Elroq 50 identity uses Elroq 85 sources. Tesla Model Y: M1 stated, 30-min 114 kW (Maximum Range sheet); max permissible mass ABSENT (only Eigengewicht 1981 kg); gap NOT closed; Skoda Elroq 85: M1 stated, Eigengewicht 1949/2125 kg only; max permissible mass ABSENT; gap NOT closed |
| 3 | OUT_OF_SCOPE | other (meta/work order) |  | `-` |  |  | no payload: work order/epic/meta record |
| 14 | OUT_OF_SCOPE | other (meta/work order) | yes | `-` |  |  | no payload: work order/epic/meta record |
| 16 | OUT_OF_SCOPE | other (FareGraph transport) |  | `d22f1476a065bef9e4b4ff58c98a52448d2f520094dcc1c835bdcf60a1516f87` |  |  | project FareGraph/platform, not CarAutopsy |
| 18 | OUT_OF_SCOPE | other (FareGraph transport) |  | `c33108fe4448f3c1c70e72976146ce7c3b201a3fca158c5015f0297b3df8013b` |  |  | project FareGraph/platform, not CarAutopsy |
| 19 | OUT_OF_SCOPE | other (FareGraph transport) |  | `45a91f84c60b4187268a4e1b5bc3fe6cf778e1841c37b05e2af8ae5f3ae9c1cc` |  |  | project FareGraph/platform, not CarAutopsy |
| 20 | OUT_OF_SCOPE | other (FareGraph transport) |  | `2c5b29e138604f349290f6960fcc8d6560ddfdb51fb7c6db8f31439aa95d8f94` |  |  | project FareGraph/platform, not CarAutopsy |
| 21 | OUT_OF_SCOPE | other (FareGraph transport) |  | `dd58b5f1bee439d82af258a80dc0040a6a8cab1d3ee5cf59f4b76e0676bbea10` |  |  | project FareGraph/platform, not CarAutopsy |
| 23 | OUT_OF_SCOPE | other (FareGraph transport) |  | `16564b7d609150591df12ac33305ba4eb96114ba9280fc8ab95ae5df353fbb36` |  |  | project FareGraph/platform, not CarAutopsy |
| 26 | OUT_OF_SCOPE | other (FareGraph transport) |  | `5de4b671e7161beedeb847f43c08de3f796677100f8b5b87b2b6cdb19ec142b2` |  |  | project FareGraph/platform, not CarAutopsy |
| 27 | OUT_OF_SCOPE | other (FareGraph transport) |  | `5fdcaa5d2961ffb24426c26e04e58cae0e359abf3c87e34ce6e2c11372d3a161` |  |  | project FareGraph/platform, not CarAutopsy |
| 28 | OUT_OF_SCOPE | other (FareGraph transport) |  | `7432469bb86dc9246e05a71147e442fe67b7eda2bcd3bbf431804a0fc490fc02` |  |  | project FareGraph/platform, not CarAutopsy |
| 29 | OUT_OF_SCOPE | other (FareGraph transport) |  | `a9148d0859815c70063baa4dd6ebfcebfc4b514d4b245674711e2156835a0001` |  |  | project FareGraph/platform, not CarAutopsy |
| 30 | OUT_OF_SCOPE | other (FareGraph transport) |  | `c1b55fc76d543a7f7c229be2a6bef3e8350ba5b16ff7879f9da6bbe1713a3d96` |  |  | project FareGraph/platform, not CarAutopsy |
| 31 | OUT_OF_SCOPE | other (FareGraph transport) |  | `a3a3e75f617eb4abb418f539ced03ee6232bbe83daf2caee1e43f71537ea98f3` |  |  | project FareGraph/platform, not CarAutopsy |
| 32 | OUT_OF_SCOPE | other (FareGraph transport) |  | `96355de6b79946bb9ab30a304f24f593b64b91844133b4278f3f49bacf2305b7` |  |  | project FareGraph/platform, not CarAutopsy |
| 33 | OUT_OF_SCOPE | other (FareGraph transport) |  | `2742a72386aeadbd9d0ed3a69de6d43ed2b6562c2e338064034b619ecdaac484` |  |  | project FareGraph/platform, not CarAutopsy |
| 34 | OUT_OF_SCOPE | other (FareGraph transport) |  | `819780527855cb7b113ceaf7aedafed9e3661d3ca12ffbefc5b1fbe2f41d3315` |  |  | project FareGraph/platform, not CarAutopsy |
| 36 | OUT_OF_SCOPE | other (FareGraph transport) |  | `5abfef411b7fefc0d8d65c56e58a1eadcce89cfc664e9edc30f22de1e805caeb` |  |  | project FareGraph/platform, not CarAutopsy |
| 37 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `cbeb2e084ed517d43d8dd1bc7d40b9d2b16033210bffacb6ff9f9813661987e0` |  |  | project FareGraph/platform, not CarAutopsy |
| 38 | OUT_OF_SCOPE | other (FareGraph transport) |  | `0313880377b3af4e81e03edd0eed7c4fec831649385b4c0fd32560d4c3a75f4d` |  |  | project FareGraph/platform, not CarAutopsy |
| 39 | OUT_OF_SCOPE | other (FareGraph transport) |  | `-` |  |  | no payload: work order/epic/meta record |
| 40 | OUT_OF_SCOPE | other (FareGraph transport) |  | `b6ef974e9fd99851e296e2e60ac8e49182c2afcb4d09267efe3a55570b91d1e2` |  |  | project FareGraph/platform, not CarAutopsy |
| 41 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `53197643077850306aeef3a8653c6ea17ee8b0c01fd5b5fd34d0b058899015f4` |  |  | project FareGraph/platform, not CarAutopsy |
| 42 | OUT_OF_SCOPE | other (FareGraph transport) |  | `cb6dec4148957da70d5cdc8649b3ccf183c55507dcf9ecee36a15d52f1e87433` |  |  | project FareGraph/platform, not CarAutopsy |
| 43 | OUT_OF_SCOPE | other (FareGraph transport) |  | `8ee42d3237a80ebfcf0d7da71cb549c0ed8a66c12a623bf1385383a3df6643d2` |  |  | project FareGraph/platform, not CarAutopsy |
| 46 | OUT_OF_SCOPE | other (FareGraph transport) |  | `c9a250baea048460b67b5e987e69c050284a29db50348f8251610f06610ce0d6` |  |  | project FareGraph/platform, not CarAutopsy |
| 47 | OUT_OF_SCOPE | other (FareGraph transport) |  | `2f2e4586356be8b057b826c1626c210a8b458a5e91c023e5211fa4de28167d74` |  |  | project FareGraph/platform, not CarAutopsy |
| 48 | OUT_OF_SCOPE | other (FareGraph transport) |  | `08cd83ce8afa02b44924dc417fc6a7d88dc4ea27d795bb59342d09904dcfa52d` |  |  | project FareGraph/platform, not CarAutopsy |
| 49 | OUT_OF_SCOPE | other (FareGraph transport) |  | `08a1fc7763f23f94112c941dabc509fcb374cb8d59258addd61d5f0999a3e895` |  |  | project FareGraph/platform, not CarAutopsy |
| 50 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `7de36f28a0e8878881c0c86dd52435c54335672af9795d61dd89b8a0b3ef6177` |  |  | project FareGraph/platform, not CarAutopsy |
| 51 | OUT_OF_SCOPE | other (FareGraph transport) |  | `d61aa83f8cdf8627b0608bf7e3683690ecb9924e69a3916fa390b94f3ac309d4` |  |  | project FareGraph/platform, not CarAutopsy |
| 53 | OUT_OF_SCOPE | other (meta/work order) | yes | `-` |  |  | no payload: work order/epic/meta record |
| 58 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `c45ecc0b78d1908a6643e2fbf3aedb9d7a8a76ca72496f09204a1a6fcbec31ad` |  |  | project FareGraph/platform, not CarAutopsy |
| 59 | OUT_OF_SCOPE | other (FareGraph transport) |  | `318538dfc1ce45d2dfa2a5f3123b33afd5b17b7589b4af0811836f626ef404f9` |  |  | project FareGraph/platform, not CarAutopsy |
| 60 | OUT_OF_SCOPE | other (FareGraph transport) |  | `48f303b111c050caa2d06cd5a7e8bf3341cb8e9388fb751431c44ced8bd8a711` |  |  | project FareGraph/platform, not CarAutopsy |
| 61 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `2633878a6de762097b31d8d7d8b1348a2212b88ecbc933005ab5289f63240fde` |  |  | project FareGraph/platform, not CarAutopsy |
| 62 | OUT_OF_SCOPE | other (FareGraph transport) |  | `0258b0d629520081b71757d7f50e1b09ae2ac318693d58f6fc4e51085c5917d6` |  |  | project FareGraph/platform, not CarAutopsy |
| 63 | OUT_OF_SCOPE | other (FareGraph transport) |  | `d44fd205d431d54525a3be80736328778554561e93264ea745e5cdb7a80e302d` |  |  | project FareGraph/platform, not CarAutopsy |
| 64 | OUT_OF_SCOPE | other (FareGraph transport) |  | `5b49dac2f2e1a8d52be9614ca861bb3da3bde2d63552ea4388fe7f26245a7a18` |  |  | project FareGraph/platform, not CarAutopsy |
| 65 | OUT_OF_SCOPE | other (FareGraph transport) |  | `0f75bbf52487d0fce95fb777d953b5a79f06fd645a59db637193b473658ba28e` |  |  | project FareGraph/platform, not CarAutopsy |
| 66 | OUT_OF_SCOPE | other (FareGraph transport) |  | `63c24acc3365bb89addf83a796f3af3b994ee2a433f3aaf95d8a1f956b3cf962` |  |  | project FareGraph/platform, not CarAutopsy |
| 67 | OUT_OF_SCOPE | other (FareGraph transport) | yes | `a10ed80682ca86a6b52d2269bd60db303834ab281d9edf5a65cd39ae7ecc7103` |  |  | project FareGraph/platform, not CarAutopsy |
| 68 | OUT_OF_SCOPE | other (FareGraph transport) |  | `66756fa2bbe6acd4257a5d298d4478beb6c5ba6b18d5640dd1c9290c2b3bd0db` |  |  | project FareGraph/platform, not CarAutopsy |
| 69 | OUT_OF_SCOPE | other (FareGraph transport) |  | `89411da5ea74ca3ce220c9cc6d0781942a77168f54c83900c14251c400924fea` |  |  | project FareGraph/platform, not CarAutopsy |
| 70 | OUT_OF_SCOPE | other (FareGraph transport) |  | `a1d7070cacb5d505e6cec1d3ae5a35dea015e3206895cd2e78e17475977eb2b1` |  |  | project FareGraph/platform, not CarAutopsy |
| 71 | OUT_OF_SCOPE | other (FareGraph transport) |  | `1845ba091f19ba6d60aa082331e69fe9294915a1075a8ff4c3920ce0e5369dad` |  |  | project FareGraph/platform, not CarAutopsy |
| 72 | OUT_OF_SCOPE | other (FareGraph transport) |  | `9ddba50a66c5c1b739bb240f3ffff4c7fb267e66f5a348c6c917210e1115ec2d` |  |  | project FareGraph/platform, not CarAutopsy |
| 73 | OUT_OF_SCOPE | other (FareGraph transport) |  | `7aac279036c63bb4d8a5bfefa9dcc6bc5cde218c9fe6e3840f25aaf6f54d5ac6` |  |  | project FareGraph/platform, not CarAutopsy |
| 74 | OUT_OF_SCOPE | other (FareGraph transport) |  | `a8ce704b9fbc66fd5f130f2bbe2349eec7b1bbf47dd61dc897c62dbe4247811b` |  |  | project FareGraph/platform, not CarAutopsy |
| 75 | OUT_OF_SCOPE | other (FareGraph transport) |  | `bf6963752115e6e8344e7e7190c098d67375b3d9dc8bc93ee3c9cb9a9f501d81` |  |  | project FareGraph/platform, not CarAutopsy |
| 76 | OUT_OF_SCOPE | other (FareGraph transport) |  | `47f5183446ac8f0f9ce157a0c5da5f4c3c8d0c99eab5aca61b84aad29e8d02b1` |  |  | project FareGraph/platform, not CarAutopsy |
| 77 | OUT_OF_SCOPE | other (FareGraph transport) |  | `fd1252c0e13d83a34221d3ddfda3f67e4de5cf7cf35442e25a14aba5dae2e6de` |  |  | project FareGraph/platform, not CarAutopsy |
| 78 | OUT_OF_SCOPE | other (FareGraph transport) |  | `337f77dbd43631b7c8917144b53546c54ee3015a356b9d55ca4629026278697e` |  |  | project FareGraph/platform, not CarAutopsy |
| 79 | OUT_OF_SCOPE | other (FareGraph transport) |  | `de8317a0680e9dedc097e08aa246635994ec9098b216c83fc1060cd13e3ddf23` |  |  | project FareGraph/platform, not CarAutopsy |
| 80 | NEEDS_OWNER | vehicle specs |  | `c58fa5fe2bd6f1509d45a6289a7beb2a9cfbfadb3a4f126cae4e7c018f0a9c91` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 81 | NEEDS_OWNER | vehicle specs |  | `a75588ee6e4d667f85762e86ffaa2449f62abced607f752fdcd84cc3e6897d31` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 82 | NEEDS_OWNER | vehicle specs |  | `07e4332f3d66d15b088ab5dec2964a03d8926252eb2d0149902eacba358abd61` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 83 | NEEDS_OWNER | vehicle specs |  | `8f5705fcb4c9fa919340a0cda24a71caaf491ce46f551164778576df5acd8ddd` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 84 | NEEDS_OWNER | vehicle specs |  | `1c21e02a470a0995eb41124a695e3e8248935cb005cd9a0d44ce2c7fe29e6156` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 85 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `424f2bf5ccbd8edc957dc991ea1b60d024fc62d2b8bce01030980906dc7cf5b2` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 86 | NEEDS_OWNER | vehicle specs |  | `0319bacef3bbc7401b0db7e0a0de6984f73cde26146b4d78e3fb73b89152b0ea` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 87 | NEEDS_OWNER | vehicle specs |  | `170124a6853fbea978a33eb3ab4e3c95107331491667aa718d5c3a0af06bb49c` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 88 | NEEDS_OWNER | vehicle specs |  | `b93964199da41bdfe1a78fee7d6fee692be07d2fe769f824b9c59a3f4148499a` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 89 | NEEDS_OWNER | vehicle specs |  | `af94af57a931cd7afa8a6f330aff34179b620175c7d9ac10e50d3fa6420d2d30` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 90 | NEEDS_OWNER | vehicle specs |  | `a8a29d3a02fdf9a3575c90efb84b59320ec9b9d3714b6f6daa97b3029cf6b73e` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 91 | NEEDS_OWNER | vehicle specs |  | `d028a4a614059b2d9c7e7fa3d65d64e66f26a5db39c95ab7bfbdedabf8916189` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 92 | NEEDS_OWNER | vehicle specs |  | `2008eebc284aae1c50eec689d1e23310c0e3fc1a251a21a0c6f0989b29ae15b5` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 93 | NEEDS_OWNER | vehicle specs |  | `cdab15bd8e2536503d2487bbff0959946504d4decba8207e700ecf5103093806` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 94 | NEEDS_OWNER | vehicle specs |  | `95c94ddd37e56f52905bd35c8afd628b573505da2d95d7a9ff017395ccb4a80a` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 95 | NEEDS_OWNER | vehicle specs |  | `1577fba9d8f24662d7053e926d498d74951bec9da8e384772593ad6ba7a8f44a` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 96 | NEEDS_OWNER | vehicle specs |  | `323cdef1e1e40382840c7ef4c087a72c4a3cf0b8c38f61056a71a78b0fdb536e` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 98 | NEEDS_OWNER | vehicle specs |  | `8d20ba45a51dc3532d0f5f0c86d781aff6c0e56ed774fb43e7a40cbb922ad7b3` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 99 | NEEDS_OWNER | vehicle specs |  | `531799428e00310b4557b02e1d9d24f9814b384723b929b1d9232768f0474806` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 100 | NEEDS_OWNER | vehicle specs |  | `428ce36e59adff44b4544efd8f87f1afea1487a037eb34c8fd51298925610e93` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 102 | NEEDS_OWNER | vehicle specs |  | `27b3e5c514b24bc85c0c27bf27d1c06a9989543ff1259df827b3cd10091cff42` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 104 | NEEDS_OWNER | vehicle specs |  | `9062ad59ec0fb9261e7fd04f7c33b189958e93b9a451e9e7eae6e16b72b9ad6f` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 107 | NEEDS_OWNER | vehicle specs |  | `134b2c35b8d7efbb6d83c2e06bacbb95519f8cd13c6eab2734b035b4267cb2e0` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 108 | NEEDS_OWNER | vehicle specs |  | `f2feae08c275e043af51400802e661ab0cf0c2a78ed268ecbf963a251cfed5a7` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 109 | NEEDS_OWNER | vehicle specs |  | `3ab343d75145cd29cc14a2f20f654fc83c0c81d514f81a00ceed60e11ce35782` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 111 | NEEDS_OWNER | vehicle specs |  | `df5ca135dbc9ed92a6572a9694f063569dc03b7dfeeeb2adc15b6be912c11092` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 112 | NEEDS_OWNER | vehicle specs |  | `2100e6bf609428fe9361bd49a85c515aaa56956ac32c66b336143fa434e2760f` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 113 | NEEDS_OWNER | vehicle specs |  | `9ae83642fec59e7e3a79a96bb9bf5fd7328022a98bb91e28f14796db36f67b05` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 114 | NEEDS_OWNER | vehicle specs |  | `70b0fdfb8d09efe181bf7bcab59abc6f16cde92957dbc0922b973360420a350e` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 116 | NEEDS_OWNER | vehicle specs |  | `866587016ae8f4f74a9b3a49bf8bbd54a341cf4d0890cc8464642bc034056e44` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 117 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `d1d3f3fe7463dbedc5e978c0386107f84937157f6d38ee5c59543662c6fa7eb0` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 118 | NEEDS_OWNER | vehicle specs |  | `d08c1cd6b18c82f1d4cc762db54e1d84048e5e2ad605ac8b945e3536d5686da4` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 119 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `74a4279477682eb54f2265d8a7e0850dd057347cb48b3c5442695eb2548aa85b` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 120 | NEEDS_OWNER | vehicle specs |  | `48ca9656982c34e2a2f941ff6026b4bdb3abed9a427219ec297ccdb0a2c3e083` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 122 | NEEDS_OWNER | vehicle specs |  | `db076815f61bea046020d8c19aad06f58e2b4f0073b1a59d7e59746efd0e8429` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 123 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `409cf365f3edca2b3d6b353f1724846165be4f35c51e551a4658e4f550e43e75` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 124 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `476d2e4c55bdcc8cde8a403ea0d73360e1166f2180f06e6d86a282462d399337` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 125 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `e7fe7a50b431bd70894763b0d3617cabed8e6a1d54b50c992681cb9cc0b663c4` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 126 | NEEDS_OWNER | AT-DE tax |  | `63ff429f9865a820e7d63289c4baa2c60a7d05365d0190bddcee113cd7d218dc` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 127 | NEEDS_OWNER | vehicle specs |  | `da43c0bedd93517c500bbe3b10e76944540860bbba150030199a02035e09eb53` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 128 | NEEDS_OWNER | AT-DE tax |  | `3364db47ee0cdc5ac70dedf5e1519d146a9d808348c62c5a26be2715d4a639bd` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 129 | NEEDS_OWNER | vehicle specs |  | `1d6b9dd1f958e4015c5598ca544422dbcc3ba8b746df36ba5ea8777fc3353453` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 130 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `d68b2213389f478dd0863ba8728304292b53cd0c962858377961d98bf65fea2c` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 131 | NEEDS_OWNER | AT-DE tax |  | `cb93e7d6a24a241a0f7cc81b8e44fae07c8c6e9c4abc629af3dd799aeeaf20ae` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 132 | NEEDS_OWNER | AT-DE tax |  | `91e7074fc1da541e2e06876bb7611415d37072b85cbe1756c2f916a48386769f` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 133 | NEEDS_OWNER | vehicle specs |  | `30f2bfb44d9fab595af764e15c39a44f3fb33b1946c436c1a718445e600f1362` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 134 | NEEDS_OWNER | vehicle specs |  | `f5bc1c4980e8e1cd1e0e9d814652c576a7bbc12ef7cfd2877cf7def9fffeb03e` |  |  | legacy MOTOR-ATLAS/PICKERL batch outside FIRST100 ledger scope; backfill decision for owner |
| 150 | ALREADY_DIGESTED | withheld (LOCAL_ONLY) | yes | `9a67b13743daadb95b5c07201b1b56e84b45b7a500cfc4f188a355cb0209343d` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 157 | ALREADY_DIGESTED | withheld (LOCAL_ONLY) | yes | `8f05f1e148bdcf4a4f475709cc912f47c96d9a46300ebc15ab27ea0f797757e5` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 158 | OUT_OF_SCOPE | other (meta/work order) | yes | `-` |  |  | no payload: work order/epic/meta record |
| 161 | OUT_OF_SCOPE | other (meta/work order) |  | `-` |  |  | no payload: work order/epic/meta record |
| 162 | ALREADY_DIGESTED | vehicle specs |  | `f9db264bcbb521665bd923c92b7acc9d9eea3ae0d8a3feb6b39d3ca79aa847b2` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 163 | ALREADY_DIGESTED | withheld (LOCAL_ONLY) | yes | `629a439f71ae5cf0c53d3107d5f416448c916dba5034c773456af56a4127bace` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 167 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `40d9d97113213a0cd4d6c5c09a88b4b904b83d2fa95782a58431650cd9b17993` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 168 | ALREADY_DIGESTED | withheld (LOCAL_ONLY) | yes | `9b2161d29e220a1ef7cc7a08e643b0ee2cb17b34367e29817342cb316609e6ea` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 171 | ALREADY_DIGESTED | withheld (LOCAL_ONLY) | yes | `4f8f18a5bf03d307ea90fb448873de854cdc19bc083c6cc1950b71e8b7f5e3d9` |  |  | digestion_register digested=true in data/research/first100/first100_family_ledger_20261205.json (main 4387837) |
| 173 | OUT_OF_SCOPE | other (meta/work order) | yes | `-` |  |  | no payload: work order/epic/meta record |
| 181 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `ce5c4aa91b3068311160009de5ece93f1e6d2a48b390851aa0c9171e02869116` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 194 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `2b195599fc37ffac02124e2268bfde588edd9269622ff66d4beca037ad443772` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 195 | NEW_USEFUL | vehicle specs |  | `3652cb511f8cb2f3c78a29b8cf9cec5c6dd5fa752fb66083dc9a45f42256d595` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 196 | NEW_USEFUL | vehicle specs |  | `3b4e934ba347c7db57d7c18ce436ff101cafab4acd88ea20eacaa170ac3a2cc3` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 197 | NEW_USEFUL | vehicle specs |  | `fc7c98d44a27180355ddef5b72a53b2e39041d51387092efeb36d6c7450172e2` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 198 | NEW_USEFUL | vehicle specs |  | `db8042faa36a36b9d7a70ee1e9bd6f81d7d85a90eef57e6f237c2734ec72d7df` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 199 | NEW_USEFUL | vehicle specs |  | `60afb9fdb618f3dbd1ed0535538ed62c8ba9a2a94582f397989b25312ed10fb3` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 200 | NEW_USEFUL | vehicle specs |  | `6c429caee35237ba730b73a0f1e23c06967ce245f7e26a7fff2931e65328bc05` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 201 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `b2af17607b69fa064506209040cdafc09e3e6d4af51479fe809eb882c98ad09c` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 203 | NEW_USEFUL | vehicle specs |  | `0b25d8986ef913ae97078234b576ac519953ff7eee8c0ef63298ac980d09c86a` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 204 | NEW_USEFUL | benchmark |  | `051b3df9a28c898ee352614a83eaf70aec5210eb655531676811b8c8c8e690be` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 205 | NEW_USEFUL | benchmark |  | `e79ad89feab8ed111c293e7656a536f49774a6da7926db01e517383cc2ada663` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 206 | NEW_USEFUL | vehicle specs |  | `931fb0accc198d82bf0c8f9f8f4e546898da3a2f64d7d0dedf287a2a2409becb` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 208 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `fa2c62f335e4c0c7b47f63d7b215a618c521b8ecc91d29aa4178c8e399139bc4` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 209 | NEW_USEFUL | vehicle specs |  | `bb86b95ec933ce415114174fd218f6860609fd5ded175215eb8b019650972467` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 211 | NEW_USEFUL | vehicle specs |  | `06452c9b0cf12f00e0e239403231fafba311316a371bf889c59e81209d7c8e23` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 212 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `8d24ba9c9bcc5539887bd06c4f9297df17149461736a5368b438d8d98a63a936` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 213 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `94601c169f7f2979a73d07d6eac5255fd336ac40d699d08c8e0add4dc39ba169` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 214 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `8222738099dac79262d945c736fc801031676aa4cf22006c27b0a08084dfee50` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 216 | NEEDS_OWNER | vehicle specs |  | `20d877b1073eb7582d6e3169dab85ef8f6367285f9be452068be23c9467c3d1e` |  |  | QWEN S024 continuation; S024 partially retracted by #224 (integrity failure) - owner to decide which files survive |
| 217 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `21441d5234668e5aa3b39449ef68147cdfc2ae57c20a37659e24936e33f95cf0` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 218 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `72e92a989d70759280a0416271cacbc64e0a7a63921bfeab2898fd11d0b2c5f3` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 219 | NEW_USEFUL | vehicle specs |  | `9a7b3eb788784744642991d320731b52e80af4faaf266cf29934c530e07a2524` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 220 | DUPLICATE | vehicle specs |  | `9a7b3eb788784744642991d320731b52e80af4faaf266cf29934c530e07a2524` |  |  | same payload SHA-256 as #219 |
| 221 | NEW_USEFUL | vehicle specs |  | `48376580718ce8083e5a372634cf28fca358a2e20a3a23f843cf646312e48be0` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 222 | NEEDS_OWNER | vehicle specs |  | `2e6f9bc8a9a2f332028c6b82885ccd90f7752ff57d69be0f0e74fa943cc59b50` |  |  | QWEN S024 continuation; S024 partially retracted by #224 (integrity failure) - owner to decide which files survive |
| 223 | NEEDS_OWNER | vehicle specs |  | `8140d65506daae5fab9cd5f6f0d5c671cff4c05b9992142e65ba5ec91068e231` |  |  | QWEN S024 continuation; S024 partially retracted by #224 (integrity failure) - owner to decide which files survive |
| 224 | NEW_USEFUL | vehicle specs |  | `002b09d0d6001b136b0979d9a426f3f921c1d0b6fd54fba739fcfc58760e7382` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 225 | NEW_USEFUL | vehicle specs |  | `7832897a7423fabe9d553ad0c480121360c653cb0c920858f28d45e4723ad1d4` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 226 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `caf39e3867798737ca9181c72b60f293ca31109274b5e4ae16ccb265087d49d2` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 227 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `93314666a030e551683cb710fb675f9137215d5768f897f9fcc8c5d81dd5f1db` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 230 | NEW_USEFUL | vehicle specs |  | `4547248f01a2b10912a812ba18c772aa8be327413f6f5bf32afc78107340f5f5` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 232 | NEW_USEFUL | energy-tariff |  | `d13c28e29d40caf85c8e5fc702d8fcfc61853b6576f579c33be9c30a0f5bb985` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 233 | NEW_USEFUL | finance |  | `ff6c07c5bbc0f8a4ad9dabfef348fcb2a173ace8cbb83e3a23742ae5edde69ed` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 234 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `d9ac92c47583d4d2f5835e6bd92f0647c09f4984d818aa5430708cc399601dca` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 235 | NEW_USEFUL | vehicle specs |  | `c18df900fff021faf458f20c3f409a972422a630e4e9e8b991e1428f344974c8` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 236 | NEW_USEFUL | vehicle specs |  | `de623f955265098126dfb2c35d2691a404df1c52d331c239f34ccb2ce5737d92` | REJECT |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 237 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `3670a6b3cdb3af908b80af7b34e7224a88808b5c2f73e18f237541efd8b34b05` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 239 | NEW_USEFUL | AT-DE tax |  | `5ad743ef691e41aedaa8f1665a51d520234d3b544c0bfef74bd9c2b3bdfb9b0d` | REJECT |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 240 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `9ed91a141ccea63bc1c04a665a5a1bef480760793eb29380668fcd4065b14d95` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 241 | NEW_USEFUL | benchmark |  | `770bd21e9fdab349bceaa2a3b369f3d8d09dcac9f572133a49e49d6621276882` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 242 | NEW_USEFUL | vehicle specs |  | `91d738e2cd53643adc94e3d7f94d90c84c31b6217a8b4a76a32e4f7b3e324871` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 243 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `3f1336ddfae84d0a1d90532c89d411c0e8ef34af51b27768ab3b08d86d450f7a` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 244 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `a7f7388eba34fa1e71a5d908b460a48205612c3d231f4a635780d1560dc72841` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 245 | NEW_USEFUL | vehicle specs |  | `60132e1499d220d26ba3435db183827da6f593a44d81cc89e9c4d860dc710f71` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 246 | NEW_USEFUL | vehicle specs |  | `9ddfccf340a411aa974d8b11ba64673e486f17b9d8dc2e47ed2c4ea1b4eb0d35` | ACCEPT_WITH_CAVEATS |  | post-ledger CarAutopsy research, payload verified, not yet in any merged ledger |
| 247 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `00b0e1ea19266ecb2a91344299a0c92b993f0e7d1715ee600f9b4b0e39d57ff4` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
| 248 | NEEDS_OWNER | withheld (LOCAL_ONLY) | yes | `84eae0ace34a4d9d2ca6e9148fb7a592100914fdf375c782d05a6833faa4f44f` |  |  | LOCAL_ONLY: recorded by locator + SHA-256 only; owner decision required |
