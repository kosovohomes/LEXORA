# Jordan Source Register — Research and Rights-Review Register

Status: **RESEARCH REGISTER ONLY — NO SOURCE CONNECTOR MAY BE ACTIVATED FROM
THIS FILE.** Every connector remains disabled until the approval workflow at
the end of this document has been completed by an authorized human reviewer
and recorded in the `sources` table (`terms_review_status` AND
`is_connection_approved`).

## Rules governing this register

1. **Official publication does NOT imply unrestricted reuse.** Copyright,
   database rights and redistribution conditions must be verified from the
   source's own terms before any material is collected or republished.
2. **Nothing in this register asserts that scraping or automated downloading
   is permitted.** Any statement about automated access is a *description of
   what is unknown or observed*, never a permission.
3. **Unknown items are marked `UNVERIFIED`.** No terms, permissions, dates or
   legal conclusions may be invented. Absence of evidence is not evidence of
   permission.
4. This register was compiled from light-weight, public, human browsing of
   publicly reachable pages (and one direct fetch attempt). It does NOT
   bypass access controls, CAPTCHAs, robots files or paywalls, and it did not
   bulk-download any material.
5. Per `docs/LEGAL_DATA_POLICY.md`, collection rules apply in full before any
   connector work: record source URL, retrieval timestamp, checksum, source
   identity, and review terms/copyright/database rights/access policies.

## Register entries

### JO-1 — Legislation and Opinion Bureau (ديوان التشريع والرأي)

| Field | Value |
|---|---|
| Source name | Legislation and Opinion Bureau (ديوان التشريع والرأي) |
| Jurisdiction | JO-NATIONAL (Hashemite Kingdom of Jordan, national) |
| Official URL | https://www.lob.gov.jo/ (observed 2026-11-26) |
| Issuing authority | Legislation and Opinion Bureau, under the Prime Ministry |
| Document types | Jordanian legislation (laws, regulations, instructions, decisions), draft bills/consultations, judicial judgments and interpretive decisions, legal opinions, studies |
| Language | Arabic (site navigation and content are Arabic; English availability `UNVERIFIED`) |
| Access method | Public website, human browsing. Programmatic/API access: `UNVERIFIED` |
| Terms of use URL | `UNVERIFIED` — no terms page identified during review |
| Copyright & redistribution status | `UNVERIFIED` — must be established before any collection or republication |
| Automated access restrictions | `UNVERIFIED` — robots.txt / rate-limit behavior not yet reviewed |
| Attribution requirements | `UNVERIFIED` |
| API availability | `UNVERIFIED` — none observed during light review |
| Review status | `not_reviewed` |
| Reviewer | `UNASSIGNED` (must be an authorized human) |
| Review date | none (register created 2026-11-26) |
| Evidence and notes | Site sections observed: التشريعات الأردنية (Jordanian legislation), مسودات مشروعات القوانين والأنظمة (drafts), الأحكام القضائية والقرارات التفسيرية (judgments/interpretive decisions), الآراء القانونية (legal opinions), الدراسات والأبحاث (studies). Public contact published on site (phone, dewanlob@lob.gov.jo). The Bureau operates the pre-enactment consultation workflow for draft laws. NOTE: an older domain (legislation.qd.gov.jo) appears in legacy references; the live domain observed is lob.gov.jo — both must be reconciled during formal review. |

### JO-2 — Official Gazette of the Hashemite Kingdom of Jordan (الجريدة الرسمية)

| Field | Value |
|---|---|
| Source name | Official Gazette (الجريدة الرسمية) — Directorate of the Official Gazette |
| Jurisdiction | JO-NATIONAL |
| Official URL | Prime Ministry portal: https://www.pm.gov.jo/ (gazette page path `/Ar/Pages/NewsPaper` observed) |
| Issuing authority | Prime Ministry — Directorate of the Official Gazette |
| Document types | Official Gazette issues (the authoritative publication channel for Jordanian laws, regulations, decisions, treaties) |
| Language | Arabic (gazette body; Arabic-first, English availability `UNVERIFIED`) |
| Access method | Public website (human). Direct fetch attempt of the gazette page returned an automated "Request Rejected" block page during review — see evidence |
| Terms of use URL | `UNVERIFIED` |
| Copyright & redistribution status | `UNVERIFIED` — gazette content copyright holder and reuse conditions must be established |
| Automated access restrictions | **Evidence of automated-access restrictions exists**: a fetch of `pm.gov.jo/Ar/Pages/NewsPaper` was rejected by the hosting provider's block page (timestamped response observed 2026-11-26). Any automated access would additionally require explicit permission — `UNVERIFIED` |
| Attribution requirements | `UNVERIFIED` |
| API availability | `UNVERIFIED` |
| Review status | `not_reviewed` |
| Reviewer | `UNASSIGNED` |
| Review date | none (register created 2026-11-26) |
| Evidence and notes | Gazette issues elsewhere on the web self-identify as "Published by the Prime Ministry – Directorate of the Official Gazette, Website: www.pm.gov.jo". The block page observed means LEXORA must NOT attempt automated collection against this host; manual human retrieval remains the only currently legitimate path pending rights review. |

### JO-3 — Jordan Open Data Portal (opendata.gov.jo)

| Field | Value |
|---|---|
| Source name | Jordanian Open Government Data portal (opendata.gov.jo) |
| Jurisdiction | JO-NATIONAL (portal aggregating government entities) |
| Official URL | https://opendata.gov.jo/ (observed 2026-11-26) |
| Issuing authority | Government of Jordan (portal operator: `UNVERIFIED` entity designation) |
| Document types | Government datasets (the Legislation and Opinion Bureau is listed as an organization on the portal); legislative datasets may exist |
| Language | Arabic and English interface observed |
| Access method | Public portal; downloads per-dataset. API availability `UNVERIFIED` |
| Terms of use URL | Portal displays a "Jordanian Open Government Data License" — **license text NOT yet reviewed** (`UNVERIFIED`) |
| Copyright & redistribution status | `UNVERIFIED` — depends on the actual license text and per-dataset terms |
| Automated access restrictions | `UNVERIFIED` |
| Attribution requirements | `UNVERIFIED` — open-data licenses commonly impose attribution; must be read from the actual license |
| API availability | `UNVERIFIED` |
| Review status | `not_reviewed` |
| Reviewer | `UNASSIGNED` |
| Review date | none (register created 2026-11-26) |
| Evidence and notes | The Legislation and Opinion Bureau appears as an organization on the portal, so licensed legislative datasets may exist here. This portal is the most promising *formally licensed* path IF the license text permits reuse — reviewing the Jordanian Open Government Data License is the highest-priority follow-up. |

### JO-4 — Ministry of Industry and Trade — Official Gazette section

| Field | Value |
|---|---|
| Source name | Ministry of Industry and Trade — Official Gazette / decisions pages |
| Jurisdiction | JO-NATIONAL (sectoral: trade, industry, companies) |
| Official URL | https://www.mit.gov.jo/EN/List/Official_Gazette (observed 2026-11-26) |
| Issuing authority | Ministry of Industry and Trade |
| Document types | Ministry decisions, instructions, price decisions, gazette references relevant to trade |
| Language | Arabic and English pages observed |
| Access method | Public website (human). Programmatic access `UNVERIFIED` |
| Terms of use URL | `UNVERIFIED` |
| Copyright & redistribution status | `UNVERIFIED` |
| Automated access restrictions | `UNVERIFIED` |
| Attribution requirements | `UNVERIFIED` |
| API availability | `UNVERIFIED` |
| Review status | `not_reviewed` |
| Reviewer | `UNASSIGNED` |
| Review date | none (register created 2026-11-26) |
| Evidence and notes | Sectoral source. Lower priority than JO-1/JO-2/JO-3 for the national corpus; include only if the corpus scope requires trade-regulatory material. |

### JO-5 — Judiciary (Judicial Council / courts publication) — candidate, identification pending

| Field | Value |
|---|---|
| Source name | Jordanian judiciary (Judicial Council / Supreme Court publications) — official portal NOT yet identified |
| Jurisdiction | JO-NATIONAL |
| Official URL | `UNVERIFIED` — no official portal confirmed during this review; must be identified and confirmed by the reviewer |
| Issuing authority | Judicial Council of Jordan |
| Document types | Court judgments, interpretive decisions |
| Language | Arabic |
| Access method | `UNVERIFIED` |
| Terms of use URL | `UNVERIFIED` |
| Copyright & redistribution status | `UNVERIFIED` |
| Automated access restrictions | `UNVERIFIED` |
| Attribution requirements | `UNVERIFIED` |
| API availability | `UNVERIFIED` |
| Review status | `not_reviewed` |
| Reviewer | `UNASSIGNED` |
| Review date | none (register created 2026-11-26) |
| Evidence and notes | The Legislation and Opinion Bureau site (JO-1) also hosts judgment/interpretive-decision sections, which may cover this need; reviewer should determine whether a separate judicial portal exists before adding entries. |

## Open rights questions (blocking connector activation)

1. Does the Legislation and Opinion Bureau publish terms of use, and do they
   permit (a) programmatic retrieval, (b) storage in a third-party system,
   (c) republication/redistribution, (d) derivative processing (extraction,
   normalization, segmentation)?
2. Who holds copyright in Official Gazette content, and does any statutory or
   express permission exist for republication of gazette material?
3. Does the "Jordanian Open Government Data License" (opendata.gov.jo) apply
   to legislative datasets, and what are its attribution / share-alike /
   commercial-use conditions? (Highest-priority review item.)
4. What robots.txt / terms-of-service restrictions apply to each host, and do
   the hosts differentiate between human and programmatic access in their
   terms (independent of technical blocks)?
5. Are there Jordanian legal requirements (e.g. officiality notices,
   "unofficial copy" disclaimers) attached to republishing Jordanian legal
   material?
6. Which entity is the authoritative source for consolidated/amended texts
   (amendment instruments vs consolidated renditions)?

## Source activation approval workflow

No source connector may be activated while `terms_review_status` is
`not_reviewed`/`under_review` or `is_connection_approved` is `false` (both
default to the closed state in the `sources` table).

1. **Identify** — a researcher adds/updates the register entry with evidence
   links (URLs, screenshots, archived terms text). Status: `under_review`.
2. **Terms review** — an authorized human reviewer reads the source's actual
   terms/license and answers the rights questions above, recording:
   - the exact terms URL and retrieval date;
   - verbatim quotes of the operative permission/limitation clauses;
   - permitted access methods (human-only vs programmatic);
   - attribution and modification requirements;
   - any prohibited use.
   Outcome: `approved`, `approved_with_conditions` (conditions recorded), or
   `denied`. Unknown → stays `under_review`/`not_reviewed`. **No inference.**
3. **Authorization decision** — a second authorized person (administrator
   role) independently approves the technical connection:
   `is_connection_approved = true` with approver identity, date and scope
   recorded in the audit trail. This is deliberately a separate human step
   from the terms review (two-person rule).
4. **Connector registration** — the connector implementation is registered
   with: scope (which document types), rate limits, identification headers,
   retry/backoff policy and the exact endpoint list, and is reviewed against
   the recorded conditions.
5. **Verification & monitoring** — before first automated collection, a
   smoke test confirms the connector honors robots/rate limits; source-check
   history and failure alerts are enabled (roadmap Milestone 1).
6. **Re-review triggers** — approval must be revisited when: terms URL
   changes, an access control appears (e.g. the block page observed for
   JO-2), the license text changes, or after 12 months.

**Current approval state for every entry in this register: NOT APPROVED.
All connectors remain disabled.**
