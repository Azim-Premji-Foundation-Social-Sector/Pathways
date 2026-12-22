// Candidates sign in on the portal's own login page, never on the site's
// /login (on a shared site that page belongs to another app and refuses
// candidate accounts). `next` is a path inside the app, e.g. /portal/applications.
export const CANDIDATE_LOGIN_PATH = '/pathways/portal/login'

export function candidateLoginUrl(next = '/portal/applications') {
  return `${CANDIDATE_LOGIN_PATH}?next=${encodeURIComponent(next)}`
}

// Only paths inside the candidate portal are followed after login.
export function safePortalNext(next) {
  const value = String(next || '')
  return value.startsWith('/portal/') && !value.startsWith('/portal/login') && !value.includes('//')
    ? value
    : '/portal/applications'
}
