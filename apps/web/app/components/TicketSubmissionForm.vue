<script setup lang="ts">
import type { TicketFormValues } from '~/utils/analyze-request'

// Submitting waits for POST /api/v1/tickets/analyze (next backend task). The form is
// complete and maps 1:1 to the request (see toAnalyzeRequest); only sending is pending.
const submissionAvailable = false

const form = reactive<TicketFormValues>({
  external_id: '',
  channel: 'email',
  subject: '',
  body: '',
  customer_email: '',
  received_at: toLocalDateTimeInput(new Date()),
  booking_reference: '',
})

const inputClass = 'mt-1 block w-full rounded-md border border-slate-300 bg-white px-3 py-2 '
  + 'text-sm shadow-sm focus:border-slate-500 focus:outline-none focus:ring-1 focus:ring-slate-500'
const labelClass = 'block text-sm font-medium text-slate-800'
const hintClass = 'mt-1 text-xs text-slate-500'
</script>

<template>
  <form
    class="space-y-6 rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
    novalidate
    @submit.prevent
  >
    <div class="grid gap-6 sm:grid-cols-2">
      <div>
        <label
          for="customer_email"
          :class="labelClass"
        >Customer email <span class="text-red-600">*</span></label>
        <input
          id="customer_email"
          v-model="form.customer_email"
          name="customer_email"
          type="email"
          autocomplete="off"
          required
          :class="inputClass"
        >
      </div>

      <div>
        <label
          for="channel"
          :class="labelClass"
        >Channel <span class="text-red-600">*</span></label>
        <select
          id="channel"
          v-model="form.channel"
          name="channel"
          required
          :class="inputClass"
        >
          <option
            v-for="option in CHANNEL_OPTIONS"
            :key="option.value"
            :value="option.value"
          >
            {{ option.label }}
          </option>
        </select>
      </div>

      <div>
        <label
          for="received_at"
          :class="labelClass"
        >Received at <span class="text-red-600">*</span></label>
        <input
          id="received_at"
          v-model="form.received_at"
          name="received_at"
          type="datetime-local"
          required
          :class="inputClass"
        >
        <p :class="hintClass">
          Your local time; sent with its time zone offset.
        </p>
      </div>

      <div>
        <label
          for="booking_reference"
          :class="labelClass"
        >Booking reference</label>
        <input
          id="booking_reference"
          v-model="form.booking_reference"
          name="booking_reference"
          type="text"
          placeholder="PF-12345"
          autocomplete="off"
          :class="inputClass"
        >
        <p :class="hintClass">
          Optional. PF- followed by 5 digits.
        </p>
      </div>

      <div>
        <label
          for="external_id"
          :class="labelClass"
        >External ticket ID</label>
        <input
          id="external_id"
          v-model="form.external_id"
          name="external_id"
          type="text"
          autocomplete="off"
          :class="inputClass"
        >
        <p :class="hintClass">
          Optional. Your own reference, echoed back.
        </p>
      </div>

      <div>
        <label
          for="subject"
          :class="labelClass"
        >Subject</label>
        <input
          id="subject"
          v-model="form.subject"
          name="subject"
          type="text"
          :class="inputClass"
        >
      </div>
    </div>

    <div>
      <label
        for="body"
        :class="labelClass"
      >Customer message <span class="text-red-600">*</span></label>
      <textarea
        id="body"
        v-model="form.body"
        name="body"
        rows="8"
        required
        :class="inputClass"
      />
    </div>

    <div class="flex flex-col gap-3 border-t border-slate-200 pt-6 sm:flex-row sm:items-center sm:justify-between">
      <p
        id="submit-status"
        class="text-sm text-slate-600"
      >
        Submitting isn't available yet: ticket analysis arrives with the backend's analyze endpoint.
      </p>
      <button
        type="submit"
        class="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:bg-slate-300"
        :disabled="!submissionAvailable"
        aria-describedby="submit-status"
      >
        Submit ticket
      </button>
    </div>
  </form>
</template>
