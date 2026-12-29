import {
  LayoutDashboard, Wallet, ArrowDownToLine, ArrowUpFromLine, Send, Receipt, History, FileText, Users, Bell, ShieldCheck, UserCog, Sparkles,
  Siren, ListChecks, Search, BarChart3, Gauge, Bot, FileStack, FlaskConical, BrainCircuit, Database, SlidersHorizontal, Globe2, ScrollText, Settings, UserPlus,
  Lightbulb, Radar, Share2, Briefcase, ServerCog,
} from "lucide-react";

export const CUSTOMER_NAV = [
  { section: "Banking", items: [
    { to: "/app", label: "Home", icon: LayoutDashboard, end: true },
    { to: "/app/insights", label: "Smart insights", icon: Lightbulb },
    { to: "/app/accounts", label: "Accounts", icon: Wallet },
    { to: "/app/assistant", label: "AI banking assistant", icon: Sparkles },
  ] },
  { section: "Move money", items: [
    { to: "/app/transfer", label: "Transfer", icon: Send },
    { to: "/app/pay", label: "Pay bills", icon: Receipt },
    { to: "/app/deposit", label: "Deposit", icon: ArrowDownToLine },
    { to: "/app/withdraw", label: "Withdraw", icon: ArrowUpFromLine },
    { to: "/app/beneficiaries", label: "Payees", icon: Users },
  ] },
  { section: "Records", items: [
    { to: "/app/transactions", label: "Transactions", icon: History },
    { to: "/app/statements", label: "Statements", icon: FileText },
  ] },
  { section: "Settings", items: [
    { to: "/app/notifications", label: "Notifications", icon: Bell },
    { to: "/app/profile", label: "Profile", icon: UserCog },
    { to: "/app/security", label: "Security", icon: ShieldCheck },
  ] },
];

export const STAFF_NAV = [
  { section: "AML command centre", items: [
    { to: "/compliance", label: "Command centre", icon: Gauge, end: true },
    { to: "/compliance/monitoring", label: "Live monitoring", icon: Radar },
    { to: "/compliance/alerts", label: "AML alerts", icon: Siren },
    { to: "/compliance/queue", label: "Suspicious queue", icon: ListChecks },
    { to: "/compliance/cases", label: "Case management", icon: Briefcase },
  ] },
  { section: "Investigation", items: [
    { to: "/compliance/network", label: "Network intelligence", icon: Share2 },
    { to: "/compliance/customers", label: "Customer 360", icon: Search },
    { to: "/compliance/transactions", label: "Transaction explorer", icon: History },
  ] },
  { section: "AI & analytics", items: [
    { to: "/compliance/analytics", label: "Risk analytics", icon: BarChart3 },
    { to: "/compliance/ml", label: "ML & predictive", icon: BrainCircuit },
    { to: "/compliance/assistant", label: "AI assistant", icon: Bot },
    { to: "/compliance/reports", label: "AI reports", icon: FileStack },
    { to: "/compliance/prompt-lab", label: "Prompt lab", icon: FlaskConical },
    { to: "/compliance/data", label: "Data & ETL", icon: Database, roles: ["ADMIN", "COMPLIANCE_OFFICER"] },
  ] },
  { section: "Administration", roles: ["ADMIN", "COMPLIANCE_OFFICER"], items: [
    { to: "/admin", label: "Admin overview", icon: ServerCog, roles: ["ADMIN"], end: true },
    { to: "/admin/users", label: "Users & roles", icon: UserPlus, roles: ["ADMIN"] },
    { to: "/admin/rules", label: "AML rules", icon: SlidersHorizontal },
    { to: "/admin/locations", label: "Geographic risk", icon: Globe2 },
    { to: "/admin/settings", label: "System settings", icon: Settings, roles: ["ADMIN"] },
    { to: "/admin/audit", label: "Audit trail", icon: ScrollText },
  ] },
  { section: "Account", items: [
    { to: "/compliance/notifications", label: "Notifications", icon: Bell },
    { to: "/compliance/security", label: "Security", icon: ShieldCheck },
  ] },
];
