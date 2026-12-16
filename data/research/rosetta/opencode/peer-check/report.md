# Peer verification report - OpenCode auditing Cline (R-CL-001)

Auditor lane: OpenCode (R-OC, issue #311)
Peer lane: Cline (R-CL, issue #312)
Peer frozen commit: 645bcb1ecd073ae77b676855d680110981ae1ffc
Peer manifest SHA256: b4e5ddbefc552a9a458287ee238194ed2b2670af15aa6307bfa0eca2daae733c
Sample size: 65002 / 128811 (50.5%)

## Verdicts

- MATCH: 63865
- CONFLICT: 1000
- INSUFFICIENT_EVIDENCE: 137
- ACCESS_BLOCKED: 0

## Normalization applied

- Make names: aliases applied (VW -> Volkswagen, etc.)
- Whitespace: collapsed in all string comparisons
- Case: case-insensitive for make and drivetrain

## Notes

- CH observations verified against independently downloaded ASTRA TAS (same artifact SHA256 as peer).
- EU observations marked INSUFFICIENT_EVIDENCE (EEA data not independently retrieved).
- Independent source classification: SAME_SOURCE_INDEPENDENT_EXTRACTION for all (single registry).
- 50%% audit does not verify the other 50%%.
