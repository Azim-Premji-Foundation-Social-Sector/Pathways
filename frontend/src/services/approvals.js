import { callMethod } from './api'

export const approvalService = {
  getMyPendingApprovals() {
    return callMethod('pathways.api.approval.get_my_pending_approvals')
  },
  recordApprovalAction(doctype, docname, action, remarks, channel = 'Digital') {
    return callMethod('pathways.api.approval.record_approval_action', {
      doctype,
      docname,
      action,
      remarks,
      channel,
    })
  },
  getApprovalDocument(doctype, docname) {
    return callMethod('pathways.api.approval.get_approval_document', { doctype, docname })
  },
  updateApprovalSteps(doctype, docname) {
    return callMethod('pathways.api.approval.update_approval_steps', { doctype, docname })
  },
  getApprovalChainStatus(doctype, docname) {
    return callMethod('pathways.api.approval.get_approval_chain_status', { doctype, docname })
  },
}
