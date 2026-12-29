import api, { download } from "./client";

const d = (p) => p.then((r) => r.data);

export const Auth = {
  login: (body) => d(api.post("/auth/login", body)),
  register: (body) => d(api.post("/auth/register", body)),
  me: () => d(api.get("/auth/me")),
  logout: () => d(api.post("/auth/logout")),
  forgot: (email) => d(api.post("/auth/forgot-password", { email })),
  reset: (token, new_password) => d(api.post("/auth/reset-password", { token, new_password })),
  changePassword: (body) => d(api.post("/auth/change-password", body)),
};

export const Me = {
  profile: () => d(api.get("/me/profile")),
  updateProfile: (body) => d(api.put("/me/profile", body)),
  dashboard: () => d(api.get("/me/dashboard")),
  notifications: (params) => d(api.get("/me/notifications", { params })),
  markRead: (id) => d(api.put(`/me/notifications/${id}/read`)),
  markAllRead: () => d(api.put("/me/notifications/read-all")),
  deleteNotification: (id) => d(api.delete(`/me/notifications/${id}`)),
  security: () => d(api.get("/me/security")),
  insights: () => d(api.get("/me/insights")),
  goals: () => d(api.get("/me/goals")),
  addGoal: (b) => d(api.post("/me/goals", b)),
  deleteGoal: (id) => d(api.delete(`/me/goals/${id}`)),
};

export const Accounts = {
  list: () => d(api.get("/accounts")),
  open: (account_type) => d(api.post("/accounts", { account_type })),
  get: (id) => d(api.get(`/accounts/${id}`)),
  setStatus: (id, body) => d(api.put(`/accounts/${id}/status`, body)),
  statement: (id, params) => download(`/accounts/${id}/statement`, params, `statement.${params.fmt}`),
};

export const Txns = {
  deposit: (b) => d(api.post("/transactions/deposit", b)),
  withdraw: (b) => d(api.post("/transactions/withdraw", b)),
  transfer: (b) => d(api.post("/transactions/transfer", b)),
  payment: (b) => d(api.post("/transactions/payment", b)),
  list: (params) => d(api.get("/transactions", { params })),
  get: (id) => d(api.get(`/transactions/${id}`)),
  holdDecision: (id, body) => d(api.post(`/transactions/${id}/hold-decision`, body)),
  exportCsv: (params) => download("/transactions/export", params, "transactions.csv"),
};

export const Beneficiaries = {
  list: () => d(api.get("/beneficiaries")),
  add: (b) => d(api.post("/beneficiaries", b)),
  rename: (id, nickname) => d(api.put(`/beneficiaries/${id}`, { nickname })),
  remove: (id) => d(api.delete(`/beneficiaries/${id}`)),
};

export const Customers = {
  search: (params) => d(api.get("/customers", { params })),
  get: (id) => d(api.get(`/customers/${id}`)),
  riskProfile: (id) => d(api.get(`/customers/${id}/risk-profile`)),
  setRisk: (id, body) => d(api.put(`/customers/${id}/risk-level`, body)),
};

export const Aml = {
  alerts: (params) => d(api.get("/aml/alerts", { params })),
  alert: (id) => d(api.get(`/aml/alerts/${id}`)),
  assignees: () => d(api.get("/aml/assignees")),
  assign: (id, assignee_id = null) => d(api.put(`/aml/alerts/${id}/assign`, { assignee_id })),
  setStatus: (id, body) => d(api.put(`/aml/alerts/${id}/status`, body)),
  comment: (id, text) => d(api.post(`/aml/alerts/${id}/comments`, { text })),
  exportCsv: (params) => download("/aml/alerts/export", params, "aml_alerts.csv"),
  rules: () => d(api.get("/aml/rules")),
  ruleTypes: () => d(api.get("/aml/rule-types")),
  createRule: (b) => d(api.post("/aml/rules", b)),
  updateRule: (id, b) => d(api.put(`/aml/rules/${id}`, b)),
  deleteRule: (id) => d(api.delete(`/aml/rules/${id}`)),
  locations: () => d(api.get("/aml/locations")),
  upsertLocation: (b) => d(api.put("/aml/locations", b)),
  deleteLocation: (c) => d(api.delete(`/aml/locations/${c}`)),
};

export const Admin = {
  users: (params) => d(api.get("/users", { params })),
  createUser: (b) => d(api.post("/users", b)),
  updateUser: (id, b) => d(api.put(`/users/${id}`, b)),
  deactivateUser: (id) => d(api.delete(`/users/${id}`)),
  settings: () => d(api.get("/settings")),
  updateSettings: (b) => d(api.put("/settings", b)),
  audit: (params) => d(api.get("/audit-logs", { params })),
};

export const Analytics = {
  compliance: (days) => d(api.get("/analytics/compliance", { params: { days } })),
  risk: (days) => d(api.get("/analytics/risk", { params: { days } })),
};

export const ML = {
  models: () => d(api.get("/ml/models")),
  evaluation: (days = 30) => d(api.get("/ml/evaluation", { params: { days } })),
  predictTxn: (b) => d(api.post("/ml/predict/transaction", b)),
  predictOutflow: (b) => d(api.post("/ml/predict/outflow", b)),
  predictSegment: (b) => d(api.post("/ml/predict/segment", b)),
  rescore: (txnId) => d(api.get(`/ml/predict/transaction/${txnId}`)),
  predictions: () => d(api.get("/ml/predictions")),
  reload: () => d(api.post("/ml/reload")),
  figureUrl: (name) => `/ml/figures/${name}`,
};

export const AI = {
  status: () => d(api.get("/ai/status")),
  chat: (message, history) => d(api.post("/ai/chat", { message, history })),
  history: () => d(api.get("/ai/chat/history")),
  insights: () => d(api.post("/ai/insights")),
  investigation: (alertId) => d(api.post(`/ai/alerts/${alertId}/investigation-report`)),
  rfi: (alertId, documents) => d(api.post(`/ai/alerts/${alertId}/rfi-letter`, { documents })),
  periodReport: (days) => d(api.post("/ai/reports/period", null, { params: { days } })),
  reports: (params) => d(api.get("/ai/reports", { params })),
  report: (id) => d(api.get(`/ai/reports/${id}`)),
  review: (id, body) => d(api.put(`/ai/reports/${id}/review`, body)),
  editReport: (id, body) => d(api.put(`/ai/reports/${id}/content`, body)),
  submitReport: (id, body) => d(api.post(`/ai/reports/${id}/submit`, body)),
  labPrompts: (alertId) => d(api.get(`/ai/prompt-lab/${alertId}`)),
  labRun: (alertId, techniques) => d(api.post(`/ai/prompt-lab/${alertId}`, { techniques })),
  downloadReport: (id, fmt) => download(`/reports/ai/${id}/download`, { fmt }, `report.${fmt}`),
  archiveReport: (id) => d(api.post(`/reports/ai/${id}/archive`)),
};

export const Data = {
  upload: (file, onProgress) => {
    const fd = new FormData();
    fd.append("file", file);
    return d(api.post("/data/upload", fd, { onUploadProgress: (e) => onProgress?.(Math.round((e.loaded / (e.total || 1)) * 100)) }));
  },
  runs: (params) => d(api.get("/data/runs", { params })),
  run: (id) => d(api.get(`/data/runs/${id}`)),
  runFile: (id, kind) => download(`/data/runs/${id}/files/${kind}`, null, `${kind}.csv`),
  analytics: () => d(api.get("/data/analytics")),
  template: () => download("/data/template", null, "cba_import_template.csv"),
  sparkDatasets: () => d(api.get("/data/spark/datasets")),
  sparkStatus: () => d(api.get("/data/spark/status")),
  sparkRun: (dataset) => d(api.post("/data/spark/run", null, { params: { dataset } })),
};

export const Health = { get: () => d(api.get("/health")) };

/* ---- CBA platform extensions ---- */
export const Intel = {
  commandCentre: (days) => d(api.get("/analytics/command-centre", { params: { days } })),
  feed: (params) => d(api.get("/monitoring/feed", { params })),
  networkCandidates: () => d(api.get("/network/candidates")),
  network: (customerId, params) => d(api.get(`/network/customers/${customerId}`, { params })),
  adminOverview: () => d(api.get("/admin/overview")),
};

export const Cases = {
  list: (params) => d(api.get("/cases", { params })),
  get: (id) => d(api.get(`/cases/${id}`)),
  create: (b) => d(api.post("/cases", b)),
  assign: (id, assignee_id = null) => d(api.put(`/cases/${id}/assign`, { assignee_id })),
  priority: (id, priority) => d(api.put(`/cases/${id}/priority`, { priority })),
  status: (id, b) => d(api.put(`/cases/${id}/status`, b)),
  note: (id, text) => d(api.post(`/cases/${id}/notes`, { text })),
  evidence: (id, b) => d(api.post(`/cases/${id}/evidence`, b)),
  upload: (id, file, { title, kind, description }) => {
    const fd = new FormData();
    fd.append("file", file); fd.append("title", title); fd.append("kind", kind); fd.append("description", description);
    return d(api.post(`/cases/${id}/evidence/upload`, fd));
  },
  link: (id, alert_ids) => d(api.post(`/cases/${id}/alerts`, { alert_ids })),
  resolve: (id, b) => d(api.post(`/cases/${id}/resolve`, b)),
};

export const Stream = {
  status: () => d(api.get("/stream/status")),
  windows: (minutes = 60) => d(api.get("/stream/windows", { params: { minutes } })),
  signals: (params) => d(api.get("/stream/signals", { params })),
  reviewSignal: (id, b) => d(api.put(`/stream/signals/${id}`, b)),
};

export const Security = {
  verifyAudit: () => d(api.get("/admin/security/audit-verify")),
  sessions: () => d(api.get("/admin/security/sessions")),
  revokeSession: (jti) => d(api.post(`/admin/security/sessions/${jti}/revoke`)),
  signOutEverywhere: (userId) => d(api.post(`/admin/users/${userId}/sign-out-everywhere`)),
  mySessions: () => d(api.get("/me/sessions")),
  signOutOthers: () => d(api.post("/me/sessions/sign-out-others")),
};
