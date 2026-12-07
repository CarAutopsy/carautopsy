# Single-page private inventory preview

The active web preview is a minimal local Node HTTP server, not Next.js or the calculation engine. Run `npm run dev -- --port 3199` in apps/web. It binds only to 127.0.0.1. All old URLs redirect to /; no financial API or vehicle detail route is served. Source data and engine remain untouched.

Reads FIRST100 v3, the public ADD_FAMILY proposals in the 209–219 digest (S024-dependent proposals withheld), all 15 MOTOR ATLAS original batches, canonical catalogue files and owner-approved approximate candidates directly. The original observation view is for the owner's private research review only, not for publication. It does not reconcile all correction addenda or deduplicate different source records as vehicles. Known restricted canonical records and potentially affected Skoda 85X/RS specifications are withheld. No private payloads, engine calls or new research.

The old app pages are removed on this draft branch; shared code and historical Git commits remain. The standalone npm build performs a JavaScript syntax check; the old Next.js lint/typecheck scripts are retained for legacy shared source and are not acceptance evidence for the preview. Local browser verification remains required.
