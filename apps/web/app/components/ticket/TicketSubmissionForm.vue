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
const HINTS: Partial<Record<keyof TicketFormValues, string>> = {
  received_at: 'Your local time; sent with its time zone offset.',
  booking_reference: 'Optional. PF- followed by 5 digits.',
  external_id: 'Optional. Your own reference, echoed back.',
}

const fieldError = (field: keyof TicketFormValues) => props.error?.fieldErrors[field]
const describedBy = (field: keyof TicketFormValues) =>
  [HINTS[field] && `${field}-hint`, fieldError(field) && `${field}-error`].filter(Boolean).join(' ') || undefined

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

function onSubmit() {
  if (props.pending) return
  emit('submit', toAnalyzeRequest(form))
}

const inputClass = 'mt-1 block w-full rounded-md border bg-white px-3 py-2 text-sm shadow-sm '
  + 'focus:outline-none focus:ring-1 disabled:bg-slate-50'
const okClass = 'border-slate-300 focus:border-slate-500 focus:ring-slate-500'
const invalidClass = 'border-red-500 focus:border-red-600 focus:ring-red-600'
const fieldClass = (field: keyof TicketFormValues) => [inputClass, fieldError(field) ? invalidClass : okClass]
const labelClass = 'block text-sm font-medium text-slate-800'
const hintClass = 'mt-1 text-xs text-slate-500'
const errorClass = 'mt-1 text-xs font-medium text-red-700'
</script>

<template>
  <form
    ref="formRef"
    class="space-y-6 rounded-lg border border-slate-200 bg-white p-6"
    novalidate
    :aria-busy="props.pending"
    @submit.prevent="onSubmit"
  >
    <div
      v-if="props.error"
      id="submission-error"
      role="alert"
      tabindex="-1"
      class="rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-900 focus:outline-none"
    >
      <p class="font-semibold">
        {{ props.error.title }}
      </p>
      <p class="mt-1">
        {{ props.error.message }}
      </p>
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
    </div>

    <div class="grid gap-6 sm:grid-cols-2">
      <div>
        <label
          for="customer_email"
          :class="labelClass"
        >{{ FIELD_LABELS.customer_email }} <span class="text-red-600">*</span></label>
        <input
          id="customer_email"
          v-model="form.customer_email"
          name="customer_email"
          type="email"
          autocomplete="off"
          required
          :class="fieldClass('customer_email')"
          :aria-invalid="!!fieldError('customer_email')"
          :aria-describedby="describedBy('customer_email')"
        >
        <p
          v-if="fieldError('customer_email')"
          id="customer_email-error"
          :class="errorClass"
        >
          {{ fieldError('customer_email') }}
        </p>
      </div>

      <div>
        <label
          for="channel"
          :class="labelClass"
        >{{ FIELD_LABELS.channel }} <span class="text-red-600">*</span></label>
        <select
          id="channel"
          v-model="form.channel"
          name="channel"
          required
          :class="fieldClass('channel')"
          :aria-invalid="!!fieldError('channel')"
          :aria-describedby="describedBy('channel')"
        >
          <option
            v-for="option in CHANNEL_OPTIONS"
            :key="option.value"
            :value="option.value"
          >
            {{ option.label }}
          </option>
        </select>
        <p
          v-if="fieldError('channel')"
          id="channel-error"
          :class="errorClass"
        >
          {{ fieldError('channel') }}
        </p>
      </div>

      <div>
        <label
          for="received_at"
          :class="labelClass"
        >{{ FIELD_LABELS.received_at }} <span class="text-red-600">*</span></label>
        <input
          id="received_at"
          v-model="form.received_at"
          name="received_at"
          type="datetime-local"
          required
          :class="fieldClass('received_at')"
          :aria-invalid="!!fieldError('received_at')"
          :aria-describedby="describedBy('received_at')"
        >
        <p
          id="received_at-hint"
          :class="hintClass"
        >
          {{ HINTS.received_at }}
        </p>
        <p
          v-if="fieldError('received_at')"
          id="received_at-error"
          :class="errorClass"
        >
          {{ fieldError('received_at') }}
        </p>
      </div>

      <div>
        <label
          for="booking_reference"
          :class="labelClass"
        >{{ FIELD_LABELS.booking_reference }}</label>
        <input
          id="booking_reference"
          v-model="form.booking_reference"
          name="booking_reference"
          type="text"
          placeholder="PF-12345"
          autocomplete="off"
          :class="fieldClass('booking_reference')"
          :aria-invalid="!!fieldError('booking_reference')"
          :aria-describedby="describedBy('booking_reference')"
        >
        <p
          id="booking_reference-hint"
          :class="hintClass"
        >
          {{ HINTS.booking_reference }}
        </p>
        <p
          v-if="fieldError('booking_reference')"
          id="booking_reference-error"
          :class="errorClass"
        >
          {{ fieldError('booking_reference') }}
        </p>
      </div>

      <div>
        <label
          for="external_id"
          :class="labelClass"
        >{{ FIELD_LABELS.external_id }}</label>
        <input
          id="external_id"
          v-model="form.external_id"
          name="external_id"
          type="text"
          autocomplete="off"
          :class="fieldClass('external_id')"
          :aria-invalid="!!fieldError('external_id')"
          :aria-describedby="describedBy('external_id')"
        >
        <p
          id="external_id-hint"
          :class="hintClass"
        >
          {{ HINTS.external_id }}
        </p>
        <p
          v-if="fieldError('external_id')"
          id="external_id-error"
          :class="errorClass"
        >
          {{ fieldError('external_id') }}
        </p>
      </div>

      <div>
        <label
          for="subject"
          :class="labelClass"
        >{{ FIELD_LABELS.subject }}</label>
        <input
          id="subject"
          v-model="form.subject"
          name="subject"
          type="text"
          :class="fieldClass('subject')"
          :aria-invalid="!!fieldError('subject')"
          :aria-describedby="describedBy('subject')"
        >
        <p
          v-if="fieldError('subject')"
          id="subject-error"
          :class="errorClass"
        >
          {{ fieldError('subject') }}
        </p>
      </div>
    </div>

    <div>
      <label
        for="body"
        :class="labelClass"
      >{{ FIELD_LABELS.body }} <span class="text-red-600">*</span></label>
      <textarea
        id="body"
        v-model="form.body"
        name="body"
        rows="8"
        required
        :class="fieldClass('body')"
        :aria-invalid="!!fieldError('body')"
        :aria-describedby="describedBy('body')"
      />
      <p
        v-if="fieldError('body')"
        id="body-error"
        :class="errorClass"
      >
        {{ fieldError('body') }}
      </p>
    </div>

    <div class="flex flex-col gap-3 border-t border-slate-200 pt-6 sm:flex-row sm:items-center sm:justify-between">
      <p
        class="text-sm text-slate-600"
        aria-live="polite"
      >
        <template v-if="props.pending">
          Analysing the ticket…
        </template>
        <template v-else>
          SupportPilot analyses the ticket; nothing is sent to the customer.
        </template>
      </p>
      <button
        type="submit"
        class="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-600 disabled:cursor-not-allowed disabled:bg-slate-400"
        :disabled="props.pending"
      >
        {{ props.pending ? 'Analysing…' : 'Analyse ticket' }}
      </button>
    </div>
  </form>
</template>
