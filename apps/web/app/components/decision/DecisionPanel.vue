<script setup lang="ts">
import type { DecisionSection, InboxPriority } from '~~/types/aliases'

/**
 * The recommended next step: the backend's decision, shown as it came (docs/api/tickets-
 * analyze.md#decision). Presentation only: no priority, rule or action is worked out here.
 * Reasons and the customer's quoted words are rendered as text, never HTML. It carries no
 * buttons: the agent reviews the facts and decides; nothing is sent or changed automatically.
 */
const props = defineProps<{
  decision?: DecisionSection | null
  rulesVersion?: string | null
}>()

const finalPriority = computed<InboxPriority | null>(() =>
  props.decision ? { level: props.decision.priority.final, source: 'rules' } : null,
)
const aiDiffers = computed(
  () => !!props.decision && props.decision.priority.ai_suggestion !== props.decision.priority.final,
)
</script>

<template>
  <WorkspaceSection
    title="Recommended next step"
    icon="i-lucide-signpost"
    source="rules"
  >
    <UnavailableState
      v-if="!props.decision"
      message="No recommendation is available for this analysis."
    />

    <div
      v-else
      class="space-y-5"
    >
      <div class="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div class="min-w-0">
          <h3 class="flex items-center gap-2 text-lg font-semibold text-highlighted">
            <UIcon
              name="i-lucide-arrow-right"
              class="size-5 shrink-0"
              aria-hidden="true"
            />
            {{ NEXT_ACTION_LABELS[props.decision.next_action.action] }}
          </h3>
          <!-- The backend's reason, as text (it may quote the customer). -->
          <p class="mt-1.5 max-w-prose text-sm leading-relaxed whitespace-pre-line text-default">
            {{ props.decision.next_action.reason }}
          </p>
        </div>
        <div class="shrink-0">
          <PrioritySign
            :priority="finalPriority"
            inline
          />
        </div>
      </div>

      <p
        v-if="aiDiffers"
        class="text-sm text-muted"
      >
        AI suggested: {{ PRIORITY_LABELS[props.decision.priority.ai_suggestion] }}.
        The final priority reflects the AI suggestion and applicable escalation rules.
      </p>

      <div>
        <h4 class="text-sm font-semibold text-highlighted">
          Why this priority
        </h4>
        <p
          v-if="!props.decision.priority.rules_fired.length"
          class="mt-1.5 text-sm text-muted"
        >
          No escalation rule applied.
        </p>
        <ul
          v-else
          class="mt-2 space-y-3"
          aria-label="Escalation rules that applied"
        >
          <li
            v-for="rule in props.decision.priority.rules_fired"
            :key="rule.rule_id"
            class="border-l-2 border-default pl-3"
          >
            <div class="flex flex-wrap items-center gap-x-2 gap-y-1">
              <span class="text-sm font-medium text-highlighted">{{ RULE_LABELS[rule.rule_id] }}</span>
              <UBadge
                :color="PRIORITY_STYLES[rule.raised_to].color"
                variant="subtle"
                :icon="PRIORITY_STYLES[rule.raised_to].icon"
                size="sm"
              >
                <span class="sr-only">Raises priority to</span>
                {{ PRIORITY_LABELS[rule.raised_to] }}
              </UBadge>
            </div>
            <p class="mt-1 max-w-prose text-sm text-muted">
              {{ rule.reason }}
            </p>
          </li>
        </ul>
      </div>

      <details class="group text-sm">
        <summary class="inline-flex cursor-pointer list-none items-center gap-1.5 text-muted">
          <UIcon
            name="i-lucide-chevron-right"
            class="size-4 transition-transform group-open:rotate-90"
            aria-hidden="true"
          />
          About this recommendation
        </summary>
        <dl class="mt-2 ml-5.5 grid gap-x-4 gap-y-1 sm:grid-cols-[9rem_1fr]">
          <dt class="text-muted">
            Matched table row
          </dt>
          <dd class="text-highlighted">
            <template v-if="props.decision.next_action.rule_id">
              {{ DECISION_ROW_LABELS[props.decision.next_action.rule_id] }}
              <code class="ml-1 text-xs text-muted">{{ props.decision.next_action.rule_id }}</code>
            </template>
            <span
              v-else
              class="text-muted"
            >Not given</span>
          </dd>
          <dt class="text-muted">
            Rules version
          </dt>
          <dd class="text-highlighted">
            {{ props.rulesVersion ?? 'Not given' }}
          </dd>
        </dl>
      </details>
    </div>

    <p
      class="mt-5 flex gap-2.5 rounded border-l-4 border-inverted bg-elevated px-4 py-3 text-sm font-medium text-highlighted"
      role="note"
    >
      <UIcon
        name="i-lucide-user-check"
        class="mt-0.5 size-4 shrink-0"
        aria-hidden="true"
      />
      Review the facts below; you decide. Nothing is sent or changed automatically.
    </p>
  </WorkspaceSection>
</template>
