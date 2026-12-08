<script setup lang="ts">
import type { VerifiedFacts } from '~~/types/aliases'

/**
 * The booking as the booking service returned it. Only a `verified` status is shown as
 * verified (green plate); anything else says why it's unknown. The reference it was looked up
 * with is a lookup key, shown with where it came from, never as proof that the booking exists.
 */
const props = defineProps<{ facts?: VerifiedFacts | null }>()

const booking = computed(() => props.facts?.booking)
const data = computed(() => (booking.value?.status === 'verified' ? booking.value.data : null))
const reference = computed(() => props.facts?.booking_reference_used ?? null)
</script>

<template>
  <WorkspaceSection
    title="Booking"
    icon="i-lucide-ticket"
    :source="data ? 'business_api' : undefined"
  >
    <UnavailableState
      v-if="!props.facts || !booking"
      message="Not part of this analysis."
    />

    <div
      v-else
      class="space-y-4"
    >
      <p
        v-if="reference"
        class="text-sm text-muted"
      >
        Looked up with
        <span class="font-medium tracking-wide text-highlighted tabular-nums">{{ reference.value }}</span>,
        {{ REFERENCE_ORIGIN_LABELS[reference.origin] }}.
      </p>

      <template v-if="data">
        <dl class="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[7rem_1fr]">
          <dt class="text-muted">
            Status
          </dt>
          <dd>
            <UBadge
              color="neutral"
              variant="outline"
            >
              {{ BOOKING_STATUS_LABELS[data.booking_status] }}
            </UBadge>
          </dd>
          <dt class="text-muted">
            Car park
          </dt>
          <dd class="text-highlighted">
            {{ data.car_park.name }}
            <span class="block text-xs text-muted">Operated by {{ data.car_park.operator }}</span>
          </dd>
          <dt class="text-muted">
            Airport
          </dt>
          <dd class="text-highlighted">
            {{ data.airport }}
          </dd>
          <dt class="text-muted">
            Arrives
          </dt>
          <dd class="text-highlighted tabular-nums">
            <time :datetime="data.starts_at">{{ formatRecordTime(data.starts_at) }}</time>
          </dd>
          <dt class="text-muted">
            Collects
          </dt>
          <dd class="text-highlighted tabular-nums">
            <time :datetime="data.ends_at">{{ formatRecordTime(data.ends_at) }}</time>
          </dd>
          <dt class="text-muted">
            Shuttle
          </dt>
          <dd class="text-highlighted">
            {{ data.shuttle_included ? 'Included' : 'Not included' }}
          </dd>
          <dt class="text-muted">
            Vehicle
          </dt>
          <dd class="tracking-wide text-highlighted tabular-nums">
            {{ data.vehicle_registration }}
          </dd>
          <dt class="text-muted">
            Customer email
          </dt>
          <dd>
            <!-- The booking's email never leaves the backend: only whether it matches. -->
            <span
              v-if="data.customer_email_matches"
              class="inline-flex items-center gap-1.5 text-highlighted"
            >
              <UIcon
                name="i-lucide-check"
                class="size-4 shrink-0"
                aria-hidden="true"
              />
              Matches the ticket's sender
            </span>
            <span
              v-else
              class="flex gap-1.5 font-medium text-warning"
            >
              <UIcon
                name="i-lucide-triangle-alert"
                class="mt-0.5 size-4 shrink-0"
                aria-hidden="true"
              />
              Different from the ticket's sender
            </span>
          </dd>
        </dl>
        <p
          v-if="!data.customer_email_matches"
          class="text-sm font-medium text-warning"
        >
          Check the customer's identity before sharing booking details.
        </p>
        <p class="text-xs text-muted">
          {{ FACT_SOURCE_LABELS[booking.source] }}<template v-if="booking.retrieved_at">
            · answered <NuxtTime
            :datetime="booking.retrieved_at"
            locale="en-GB" date-style="medium" time-style="short"
          />
          </template>
        </p>
      </template>

      <FactUnknown
        v-else-if="booking.status !== 'verified'"
        :status="booking.status"
        :source="booking.source"
        :reason="booking.reason"
        :retrieved-at="booking.retrieved_at"
        not-found="The booking service has no booking with this reference."
      />
    </div>
  </WorkspaceSection>
</template>
