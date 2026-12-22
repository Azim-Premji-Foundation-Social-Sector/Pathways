// Roles offered on the Shortlisting and Selection Committee dialogs
// (Committee Member Row.designation_label). "External expert" also sets the
// member's External flag; there is no separate External switch.
export const EXTERNAL = 'External expert'
export const COMMITTEE_ROLES = ['Member', 'Chairperson', 'Subject expert', EXTERNAL, 'Member secretary']

// A custom role already saved stays selectable.
export function roleOptions(current) {
  const list = current && !COMMITTEE_ROLES.includes(current) ? [current, ...COMMITTEE_ROLES] : COMMITTEE_ROLES
  return list.map((r) => ({ label: r, value: r }))
}

// Committee & Interviewer Pool (Master Setup). The options APIs list every
// staff user (so current members keep their names) and flag pool members;
// once anyone is in the pool, the pickers offer only them.
export const poolActive = (users) => users.some((u) => u.in_pool)
export const pickable = (users) => (poolActive(users) ? users.filter((u) => u.in_pool) : users)

// A new committee row, with the role and External flag set in the pool.
export function newMemberRow(user) {
  const external = !!user.pool_is_external_expert
  return {
    member: user.name,
    designation_label: user.pool_designation_label || (external ? EXTERNAL : 'Member'),
    is_external_expert: external || user.pool_designation_label === EXTERNAL,
  }
}
