<template>
  <div class="min-h-screen bg-slate-50 text-slate-900">
    <header class="border-b border-slate-200 bg-white">
      <div class="mx-auto flex max-w-5xl items-center justify-between gap-6 px-6 py-3">
        <div class="flex items-center gap-8">
          <NuxtLink
            to="/"
            class="text-lg font-semibold tracking-tight"
          >
            SupportPilot
          </NuxtLink>
          <nav aria-label="Main">
            <NuxtLink
              to="/tickets/new"
              class="text-sm text-slate-600 hover:text-slate-900"
              active-class="font-medium text-slate-900"
            >
              New ticket
            </NuxtLink>
          </nav>
        </div>
        <BackendStatus />
      </div>
    </header>
    <ReplayModeBanner />
    <main class="mx-auto max-w-5xl px-6 py-8">
      <slot />
    </main>
  </div>
</template>
