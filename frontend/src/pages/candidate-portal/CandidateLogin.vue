<template>
  <CandidatePortalLayout>
    <div class="mx-auto max-w-md px-4 py-12 sm:px-6">
      <div class="overflow-hidden rounded-2xl border bg-white shadow-sm">
        <div class="border-b bg-brand-50 px-6 py-5">
          <span class="flex h-10 w-10 items-center justify-center rounded-full bg-brand-700 text-white">
            <FeatherIcon name="user" class="h-5 w-5" />
          </span>
          <h1 class="mt-3 font-heading text-xl font-bold text-gray-900">Candidate login</h1>
          <p class="mt-1 text-sm text-gray-600">
            Log in to track your applications. Use the login details we emailed you after you applied.
          </p>
        </div>

        <form class="flex flex-col gap-4 px-6 py-6" data-testid="candidate-login" @submit.prevent="login">
          <FormControl
            v-model="form.usr"
            type="text"
            label="Email, mobile number or Candidate ID"
            autocomplete="username"
            name="usr"
          />
          <FormControl v-model="form.pwd" type="password" label="Password" autocomplete="current-password" name="pwd" />
          <button type="button" class="-mt-2 self-end text-xs font-medium text-brand-700 hover:underline" @click="openForgot">
            Forgot password?
          </button>
          <p v-if="error" class="rounded-md bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{{ error }}</p>
          <Button type="submit" variant="solid" size="md" :class="BTN_BRAND" :loading="busy" :disabled="!form.usr.trim() || !form.pwd">
            Log in
          </Button>
          <p class="text-center text-sm text-gray-600">
            New here?
            <RouterLink to="/portal/jobs" class="font-medium text-brand-700 hover:underline">See open positions</RouterLink>
            and apply; your login is emailed to you.
          </p>
        </form>
      </div>
      <p class="mt-6 text-center text-xs text-gray-500">
        NLSIU staff and committee members:
        <a href="/login?redirect-to=/pathways" class="font-medium text-brand-700 hover:underline">staff login</a>
      </p>
    </div>

    <!-- Forgot password: a reset link to the account's own email -->
    <Dialog v-model="forgot.open" :options="{ size: 'sm' }">
      <template #body>
        <div class="px-6 pb-6 pt-7">
          <template v-if="!forgot.sent">
            <h2 class="font-heading text-lg font-bold text-gray-900">Reset your password</h2>
            <p class="mt-2 text-sm text-gray-600">
              Enter the email, mobile number or Candidate ID you log in with. We will email a link to set a new password.
            </p>
            <FormControl v-model="forgot.login" class="mt-4" type="text" label="Email, mobile number or Candidate ID" />
          </template>
          <template v-else>
            <h2 class="font-heading text-lg font-bold text-gray-900">Check your inbox</h2>
            <p class="mt-2 text-sm text-gray-600">{{ forgot.sent }} Not there? Check your spam folder.</p>
          </template>
          <p v-if="forgot.error" class="mt-4 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">{{ forgot.error }}</p>
          <div class="mt-6 flex flex-col gap-2">
            <Button
              v-if="!forgot.sent"
              variant="solid"
              size="lg"
              :class="BTN_BRAND"
              :loading="forgot.sending"
              :disabled="!forgot.login.trim()"
              @click="sendReset"
            >
              Email me a reset link
            </Button>
            <Button size="lg" :disabled="forgot.sending" @click="forgot.open = false">{{ forgot.sent ? 'Done' : 'Cancel' }}</Button>
          </div>
        </div>
      </template>
    </Dialog>
  </CandidatePortalLayout>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { Button, Dialog, FeatherIcon, FormControl } from 'frappe-ui'
import CandidatePortalLayout from '@/layouts/CandidatePortalLayout.vue'
import { useSessionStore } from '@/stores/session'
import { callMethod } from '@/services/api'
import { BTN_BRAND } from '@/utils/buttonStyles'
import { safePortalNext } from '@/utils/candidateLogin'

const session = useSessionStore()
const route = useRoute()
const router = useRouter()

const form = reactive({ usr: '', pwd: '' })
const busy = ref(false)
const error = ref('')

const next = () => safePortalNext(route.query.next)

// Already signed in: go on (staff to their own home).
onMounted(async () => {
  if (!session.isLoggedIn) {
    // The "Forgot password" link in the login email.
    if (route.query.forgot) openForgot()
    return
  }
  await session.fetchRoles()
  goOn()
})

function goOn() {
  if (session.isStaff) {
    window.location.href = '/pathways'
    return
  }
  router.replace(next())
}

// Frappe's standard login, without the site login page's own fields, so a
// shared site's staff/student login rules are not applied to candidates.
async function login() {
  if (busy.value) return
  busy.value = true
  error.value = ''
  try {
    const headers = { Accept: 'application/json', 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8' }
    if (window.csrf_token && window.csrf_token !== '{{ csrf_token }}') headers['X-Frappe-CSRF-Token'] = window.csrf_token
    const res = await fetch('/api/method/login', {
      method: 'POST',
      headers,
      body: new URLSearchParams({ usr: form.usr.trim(), pwd: form.pwd }),
    })
    const data = await res.json().catch(() => ({}))
    if (res.ok && data.verification) {
      // Two-factor sign-in needs the site's login page.
      window.location.href = `/login?redirect-to=${encodeURIComponent('/pathways' + next())}`
      return
    }
    if (!res.ok) {
      error.value =
        res.status === 429
          ? 'Too many attempts. Please wait a few minutes and try again.'
          : 'Incorrect login or password. Use the email, mobile number or Candidate ID from your login email.'
      return
    }
    session.refreshUser()
    await session.fetchRoles(true)
    goOn()
  } catch {
    error.value = 'Could not log in. Check your connection and try again.'
  } finally {
    busy.value = false
  }
}

// ----- forgot password
const forgot = reactive({ open: false, login: '', sending: false, sent: '', error: '' })

function openForgot() {
  Object.assign(forgot, { open: true, login: form.usr.trim(), sending: false, sent: '', error: '' })
}

async function sendReset() {
  forgot.sending = true
  forgot.error = ''
  try {
    const result = await callMethod('pathways.utils.candidate_account.send_candidate_password_reset', { login: forgot.login.trim() })
    forgot.sent = result?.message || 'If a candidate account matches, a reset link has been emailed to it.'
  } catch (e) {
    const message = e?.messages?.[0] || ''
    forgot.error =
      /rate limit|too many/i.test(message) || e?.exc_type === 'TooManyRequestsError'
        ? 'Too many reset emails were asked for. Please try again in an hour.'
        : message || 'Could not send the reset email. Please try again.'
  } finally {
    forgot.sending = false
  }
}
</script>
