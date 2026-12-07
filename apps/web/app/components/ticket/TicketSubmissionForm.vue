<script setup lang="ts">
import type { AnalyzeTicketRequest } from '~~/types/aliases'
import type { AnalysisUiError } from '~/utils/api-errors'
import type { TicketFormValues } from '~/utils/analyze-request'

/**
 * Presentation only: collects the ticket, emits the request, shows the state it's given.
 * Validation is the backend's (its field messages are shown next to each field); the form
 * keeps its values when an error comes back, so the agent can correct or retry.
 */
const props = defineProps<{
  pending?: boolean
  error?: AnalysisUiError | null
}>()
const emit = defineEmits<{ submit: [request: AnalyzeTicketRequest] }>()

const form = reactive<TicketFormValues>({
  external_id: '',
  channel: 'email',
  subject: '',
  body: '',
  customer_email: '',
  received_at: toLocalDateTimeInput(new Date()),
  booking_reference: '',
})

const FIELD_LABELS: Record<keyof TicketFormValues, string> = {
  customer_email: 'Customer email',
  channel: 'Channel',
  received_at: 'Received at',
  booking_reference: 'Booking reference',
  external_id: 'External ticket ID',
  subject: 'Subject',
  body: 'Customer message',
}
// Shown under the field. Nuxt UI links hints and errors to the input with aria-describedby.
const HINTS: Partial<Record<keyof TicketFormValues, string>> = {
  received_at: 'Your local time; sent with its time zone offset.',
  booking_reference: 'Optional. PF- followed by 5 digits.',
  external_id: 'Optional. Your own reference, echoed back.',
}

const fieldError = (field: keyof TicketFormValues) => props.error?.fieldErrors[field]

// Errors for fields the form doesn't have (shouldn't happen, but never hide one).
const otherFieldErrors = computed(() =>
  Object.entries(props.error?.fieldErrors ?? {}).filter(([field]) => !(field in FIELD_LABELS)),
)

const formRef = ref<HTMLFormElement>()
watch(() => props.error, async (error) => {
  if (!error) return
  await nextTick()
  // Move focus to the first invalid field, or to the error summary.
  const target = formRef.value?.querySelector<HTMLElement>('[aria-invalid="true"]')
    ?? formRef.value?.querySelector<HTMLElement>('#submission-error')
  target?.focus()
})

// Limits from the analyze contract (docs/api/tickets-analyze.md#request). Shown as counts so
// the agent sees them before submitting; the backend still enforces them.
const LIMITS = { subject: 200, body: 5000 } as const
const counter = (field: 'subject' | 'body') =>
  `${form[field].length.toLocaleString('en')} / ${LIMITS[field].toLocaleString('en')}`
const overLimit = (field: 'subject' | 'body') => form[field].length > LIMITS[field]

function onSubmit() {
  if (props.pending) return
  emit('submit', toAnalyzeRequest(form))
}
</script>

<template>
  <form
    ref="formRef"
    class="space-y-6"
    novalidate
    :aria-busy="props.pending"
    @submit.prevent="onSubmit"
  >
    <UAlert
      v-if="props.error"
      id="submission-error"
      role="alert"
      tabindex="-1"
      color="error"
      variant="subtle"
      icon="i-lucide-circle-alert"
      :title="props.error.title"
      class="focus:outline-none"
    >
      <template #description>
        <p>{{ props.error.message }}</p>
        <ul
          v-if="otherFieldErrors.length"
          class="mt-2 list-disc pl-5"
        >
          <li
            v-for="[field, message] in otherFieldErrors"
            :key="field"
          >
            {{ field }}: {{ message }}
          </li>
        </ul>
      </template>
    </UAlert>

    <!-- One surface; sections are separated by dividers, not boxed separately. -->
    <div class="max-w-3xl overflow-hidden rounded bg-default ring-1 ring-default">
      <fieldset class="p-6">
        <legend class="float-left w-full">
          <span class="block text-base font-bold text-highlighted">Customer's message</span>
          <span class="mt-0.5 block text-sm text-muted">
            Paste it as the customer wrote it. The AI reads only the subject and the message.
          </span>
        </legend>
        <div class="clear-left space-y-5 pt-5">
          <UFormField
            :label="FIELD_LABELS.subject"
            name="subject"
            :hint="counter('subject')"
            :error="fieldError('subject')"
            :ui="{ hint: overLimit('subject') ? 'text-error' : 'text-muted tabular-nums' }"
          >
            <UInput
              id="subject"
              v-model="form.subject"
              name="subject"
              placeholder="Optional"
              class="w-full"
            />
          </UFormField>
          <UFormField
            :label="FIELD_LABELS.body"
            name="body"
            required
            :hint="counter('body')"
            :error="fieldError('body')"
            :ui="{ hint: overLimit('body') ? 'text-error' : 'text-muted tabular-nums' }"
          >
            <UTextarea
              id="body"
              v-model="form.body"
              name="body"
              :rows="9"
              required
              placeholder="The customer's message"
              class="w-full"
            />
          </UFormField>
        </div>
      </fieldset>

      <fieldset class="border-t border-default p-6">
        <legend class="float-left w-full text-base font-bold text-highlighted">
          Customer
        </legend>
        <div class="clear-left grid gap-5 pt-5 sm:grid-cols-2">
          <UFormField
            :label="FIELD_LABELS.customer_email"
            name="customer_email"
            required
            :error="fieldError('customer_email')"
          >
            <UInput
              id="customer_email"
              v-model="form.customer_email"
              name="customer_email"
              type="email"
              autocomplete="off"
              required
              class="w-full"
            />
          </UFormField>
          <UFormField
            :label="FIELD_LABELS.booking_reference"
            name="booking_reference"
            :help="HINTS.booking_reference"
            :error="fieldError('booking_reference')"
          >
            <UInput
              id="booking_reference"
              v-model="form.booking_reference"
              name="booking_reference"
              placeholder="PF-12345"
              autocomplete="off"
              class="w-full"
            />
          </UFormField>
        </div>
      </fieldset>

      <fieldset class="border-t border-default p-6">
        <legend class="float-left w-full text-base font-bold text-highlighted">
          Ticket details
        </legend>
        <div class="clear-left grid gap-5 pt-5 sm:grid-cols-3">
          <UFormField
            :label="FIELD_LABELS.channel"
            name="channel"
            required
            :error="fieldError('channel')"
          >
            <USelect
              id="channel"
              v-model="form.channel"
              name="channel"
              :items="[...CHANNEL_OPTIONS]"
              required
              class="w-full"
            />
          </UFormField>
          <UFormField
            :label="FIELD_LABELS.received_at"
            name="received_at"
            required
            :help="HINTS.received_at"
            :error="fieldError('received_at')"
          >
            <UInput
              id="received_at"
              v-model="form.received_at"
              name="received_at"
              type="datetime-local"
              required
              class="w-full"
            />
          </UFormField>
          <UFormField
            :label="FIELD_LABELS.external_id"
            name="external_id"
            :help="HINTS.external_id"
            :error="fieldError('external_id')"
          >
            <UInput
              id="external_id"
              v-model="form.external_id"
              name="external_id"
              autocomplete="off"
              class="w-full"
            />
          </UFormField>
        </div>
      </fieldset>

      <div class="flex flex-col-reverse gap-3 border-t border-default bg-muted px-6 py-4 sm:flex-row sm:items-center sm:justify-between">
        <p
          class="text-sm text-muted"
          aria-live="polite"
        >
          <template v-if="props.pending">
            Storing and analysing the ticket…
          </template>
          <template v-else>
            Nothing is sent to the customer.
          </template>
        </p>
        <UButton
          type="submit"
          icon="i-lucide-signpost"
          :loading="props.pending"
          :disabled="props.pending"
          :label="props.pending ? 'Analysing…' : 'Analyse ticket'"
        />
      </div>
    </div>
  </form>
</template>
