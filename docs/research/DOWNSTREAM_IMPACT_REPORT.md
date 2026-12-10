# S024 downstream impact

CarAutopsy main examined at `e4447f3de98ba43d3fe40074d1ed34bae2e687dd`.

| Surface | Evidence and disposition |
|---|---|
| Research staging | The retained, rehashed public S024 payloads in NEXUS #216, #222 and #223 contain eight file blocks in total. #223 contains the three files named in #224. #216 and #222 are held for independent revalidation. LOCAL_ONLY receipts #213 and #218 were scoped by metadata only. |
| Open CarAutopsy PR #279 | Pinned draft `8bce45239c462b0bb6917166ac1f085f2f04eb39` contains both a human digest and machine digest based on #216. The digest counts Volvo EC40 and Polestar 4 and records six configurations in the audit notes. Hold those dependent claims. Keep the cumulative Nordic count and completeness claim out of any accepted totals. |
| Other open PRs | Pin and literal checks found no S024 file or digest dependency in #275–#278, #267, #272 or #273. This establishes no literal link in the checked surfaces. It cannot rule out manually copied values without provenance. |
| Merged records and fixtures | Checked baseline paths for S024/S025 IDs, known payload hashes and affected family labels. No linked occurrence was found in the baseline catalogue, checked-in web data or TCO fixture files. |
| Existing exports | Checked the tracked export. Historical deployment artifacts and external consumers were outside the verified baseline. Preserve existing artifacts and block new verified exports until acceptance. |
| Legacy manual calculation workflow | The existing calculation used a separate inline example without the publication readiness gate. The remediation applies the provenance gate to its input boundary. |

Known quarantines are encoded in the executable retraction register. The
affected rows in draft #279 require disposition before that draft can be
accepted. This remediation leaves the original PR head and files intact.
