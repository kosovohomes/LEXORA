# Initial Data Model (logical)

## jurisdictions
- id (UUID)
- country_code (ISO 3166-1 alpha-2)
- jurisdiction_code (e.g. JO-NATIONAL, AE-FEDERAL, AE-DU)
- name
- parent_jurisdiction_id (nullable)

## sources
- id
- jurisdiction_id
- authority_name
- source_name
- canonical_url
- source_type (official_gazette, ministry, court, regulator, etc.)
- access_method
- terms_and_rights_review_status
- check_frequency
- last_checked_at
- last_successful_check_at
- health_status

## instruments
- id
- jurisdiction_id
- instrument_type
- official_title
- title_ar
- title_en
- instrument_number
- year
- issuing_authority
- publication_date
- effective_date
- repeal_date (nullable)
- legal_status (unknown, in_force, amended, repealed, partially_repealed, etc.)
- language
- source_id
- source_url
- source_checksum
- retrieved_at
- verification_status
- supersedes_instrument_id (nullable)

## instrument_versions
- id
- instrument_id
- version_label
- valid_from
- valid_to (nullable)
- source_basis
- verification_status
- created_at

## provisions
- id
- instrument_version_id
- parent_provision_id (nullable)
- provision_type (article, paragraph, clause, schedule)
- provision_number
- heading
- text_original
- text_normalized
- page_start
- page_end

## amendments
- id
- amending_instrument_id
- affected_instrument_id
- affected_provision_id (nullable)
- amendment_type
- effective_date
- verification_status
- evidence_reference

## document_chunks
- id
- instrument_version_id
- provision_id (nullable)
- chunk_text
- language
- embedding
- token_count
- chunk_sequence

## source_checks
- id
- source_id
- checked_at
- outcome
- discovered_items_count
- error_summary
- run_reference

## audit_events
- id
- actor_type
- actor_id
- action
- target_type
- target_id
- timestamp
- details_json

This is a starting logical model. Convert it into reviewed SQL migrations before production use.
