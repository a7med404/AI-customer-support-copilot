import type { InformationSource } from '~~/types/aliases'

/**
 * Sign-plate colours per information source (tokens in assets/css/main.css). The colour helps;
 * the plate's text label (SOURCE_LABELS) always carries the meaning on its own.
 */
export const SOURCE_PLATE_CLASSES: Record<InformationSource, string> = {
  ticket: 'bg-plate-customer text-plate-customer-ink',
  llm: 'bg-plate-ai text-plate-ai-ink',
  business_api: 'bg-plate-verified text-plate-verified-ink',
  policy_retrieval: 'bg-plate-policy text-plate-policy-ink',
  rules: 'bg-plate-rules text-plate-rules-ink ring-2 ring-inset ring-plate-customer',
}

/** A section with no data yet: a neutral plate, so it doesn't claim any source. */
export const EMPTY_PLATE_CLASSES = 'bg-plate-none text-plate-none-ink'
