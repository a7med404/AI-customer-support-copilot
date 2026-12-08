<script setup lang="ts">
import type { VerifiedFacts } from '~~/types/aliases'

/**
 * Payment and refunds as their services returned them. Each part stands alone: a verified
 * payment with an unknown refund (or the reverse) shows what is known and why the rest isn't.
 * A verified empty refund list is a fact ("no refunds"), not an unknown.
 */
const props = defineProps<{ facts?: VerifiedFacts | null }>()

const payment = computed(() => props.facts?.payment)
const refund = computed(() => props.facts?.refund)
const paymentData = computed(() => (payment.value?.status === 'verified' ? payment.value.data : null))
const refundData = computed(() => (refund.value?.status === 'verified' ? refund.value.data : null))
const anyVerified = computed(() => Boolean(paymentData.value || refundData.value))

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`
}
</script>

<template>
  <WorkspaceSection
    title="Payment and refunds"
    icon="i-lucide-receipt"
    :source="anyVerified ? 'business_api' : undefined"
  >
    <UnavailableState
      v-if="!props.facts || !payment || !refund"
      message="Not part of this analysis."
    />

    <div
      v-else
      class="space-y-5"
    >
      <div>
        <h3 class="mb-2 text-sm font-semibold text-highlighted">
          Payment
        </h3>
        <template v-if="paymentData">
          <dl class="grid gap-x-4 gap-y-2 text-sm sm:grid-cols-[7rem_1fr]">
            <dt class="text-muted">
              Status
            </dt>
            <dd>
              <UBadge
                color="neutral"
                variant="outline"
              >
                {{ PAYMENT_STATUS_LABELS[paymentData.payment_status] }}
              </UBadge>
            </dd>
            <dt class="text-muted">
              Booking price
            </dt>
            <dd class="text-highlighted tabular-nums">
              {{ formatMoney(paymentData.booking_price) }}
            </dd>
            <dt class="text-muted">
              Charges
            </dt>
            <dd class="text-highlighted">
              {{ count(paymentData.successful_charges, 'successful charge', 'successful charges') }}
              of {{ count(paymentData.charges.length, 'attempt', 'attempts') }}
            </dd>
          </dl>
          <ul
            class="mt-3 divide-y divide-default border-y border-default text-sm"
            aria-label="Charges"
          >
            <li
              v-for="charge in paymentData.charges"
              :key="charge.transaction_reference"
              class="py-2"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-medium text-highlighted tabular-nums">{{ formatMoney(charge.amount) }}</span>
                <UBadge
                  color="neutral"
                  variant="outline"
                  size="sm"
                >
                  {{ CHARGE_STATUS_LABELS[charge.status] }}
                </UBadge>
              </div>
              <p class="mt-0.5 text-xs text-muted tabular-nums">
                {{ PAYMENT_METHOD_LABELS[charge.method] }} ·
                <time :datetime="charge.created_at">{{ formatRecordTime(charge.created_at) }}</time>
                · {{ charge.transaction_reference }}
              </p>
            </li>
          </ul>
          <p class="mt-2 text-xs text-muted">
            {{ FACT_SOURCE_LABELS[payment.source] }}<template v-if="payment.retrieved_at">
              · answered <NuxtTime
            :datetime="payment.retrieved_at"
            locale="en-GB" date-style="medium" time-style="short"
          />
            </template>
          </p>
        </template>
        <FactUnknown
          v-else-if="payment.status !== 'verified'"
          :status="payment.status"
          :source="payment.source"
          :reason="payment.reason"
          :retrieved-at="payment.retrieved_at"
          not-found="The payment service has no payment record for this booking. That isn't the same as unpaid."
        />
      </div>

      <div>
        <h3 class="mb-2 text-sm font-semibold text-highlighted">
          Refunds
        </h3>
        <template v-if="refundData">
          <p
            v-if="!refundData.refunds.length"
            class="text-sm text-highlighted"
          >
            No refunds on record.
          </p>
          <ul
            v-else
            class="divide-y divide-default border-y border-default text-sm"
            aria-label="Refunds"
          >
            <li
              v-for="item in refundData.refunds"
              :key="item.refund_reference"
              class="py-2"
            >
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="font-medium text-highlighted tabular-nums">{{ formatMoney(item.amount) }}</span>
                <UBadge
                  color="neutral"
                  variant="outline"
                  size="sm"
                >
                  {{ REFUND_STATUS_LABELS[item.status] }}
                </UBadge>
              </div>
              <p class="mt-0.5 text-xs text-muted tabular-nums">
                Requested <time :datetime="item.requested_at">{{ formatRecordTime(item.requested_at) }}</time>
                <template v-if="item.paid_at">
                  · paid <time :datetime="item.paid_at">{{ formatRecordTime(item.paid_at) }}</time>
                </template>
                · {{ item.refund_reference }}
              </p>
            </li>
          </ul>
          <p class="mt-2 text-xs text-muted">
            {{ FACT_SOURCE_LABELS[refund.source] }}<template v-if="refund.retrieved_at">
              · answered <NuxtTime
            :datetime="refund.retrieved_at"
            locale="en-GB" date-style="medium" time-style="short"
          />
            </template>
          </p>
        </template>
        <FactUnknown
          v-else-if="refund.status !== 'verified'"
          :status="refund.status"
          :source="refund.source"
          :reason="refund.reason"
          :retrieved-at="refund.retrieved_at"
          not-found="The refund service has no refund records for this booking."
        />
      </div>
    </div>
  </WorkspaceSection>
</template>
