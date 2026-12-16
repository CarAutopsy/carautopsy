"""Hand-listed catalogue populations, so count tests reconcile IDs, not just totals.

The EEA population is frozen by the committed A08 mass-correction proposal.
"""

# Curated records present at the A08 repair (frozen historical baseline).
A08_CURATED_IDS = frozenset({
    "fiat.500e.hatch.42kwh",
    "kia.ev3.my25.long-range-fwd",
    "kia.ev3.standard-range-air",
    "renault.5.etech.52kwh-150",
    "renault.scenic.etech.220-long-range-iconic",
    "tesla.model-3.highland.rwd-60",
    "tesla.model-y.hinterradantrieb.rwd",
    "tesla.model-y.juniper.rwd-60",
    "volkswagen.id3.neo.79-style",
    "vw.tiguan.2026.tdi-150",
})

# ROADWORTHY III recovery assets (owner-confirmed intentional). Status: proposed.
ROADWORTHY_III_IDS = frozenset({
    "alfa-romeo.junior.elettrica",
    "audi.q4-etron.40-advanced",
    "bmw.ix1.xdrive30",
    "citroen.c3.etank.113-standard-you",
    "fiat.grande-panda.electro.la-prima",
    "jeep.avenger.elettrica.longitude",
    "peugeot.2008.etank.156-style",
    "peugeot.208.etank.156-gt-exclusive",
    "renault.megane.etech.220-long-range-techno",
    "renault.r4.etech.150-techno",
})
